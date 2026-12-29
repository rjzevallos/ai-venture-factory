"""Virtual company: departments, employees with verified skills, Director staffing and the org report.

The registry (config/company.json) maps every employee onto an existing workflow capability
(harness/role in local_workflow) and template task. It adds no orchestration: venture plans the
selected tasks and the existing runner executes them with the project's active worker.

Startup, Software and Marketing are the base departments, always present. A project registry may add dynamic
departments; their roles are declared in `capabilities` and never redefine a base role.
"""

from hashlib import sha256
from html import escape
import json
import os
from pathlib import Path
import re

from . import local_workflow, mvp_build, settings, venture, words
from .authorization import contains_secret
from .checkpoints import _encode, _unique
from .model_usage import attempt_model, receipt_rows
from .reporting.validator import CSP, CSS, read_regular

ROOT = settings.DATA
_ID = re.compile(r'[a-z][a-z0-9-]{1,47}\Z')
_PROVIDERS = {'gateway', 'strata-local', 'python-local', 'profile'}  # defaults of a registry; a project shows its own profile
_FIELDS = {'id', 'department', 'title', 'manager', 'model', 'responsibilities', 'skills', 'tools', 'contract',
           'quality', 'escalation'}
_OPTIONAL = {'capabilities', 'tasks', 'practice', 'status', 'needs', 'competencies', 'origin'}
BASE_DEPARTMENTS = frozenset(local_workflow._ROLES)
DEPARTMENT_LISTS = ('responsibilities', 'competencies', 'dependencies', 'inputs', 'deliverables', 'acceptance')
# Labels of what already happens around a worker; none of them grants a permission or gives the model a tool.
DRAFT_TOOL, FILE_TOOL = 'none (draft-only worker)', 'none (file/v1 proposals only)'
STATIC_TOOL, ISOLATED_TOOL = 'static deliverable checks (Python)', 'isolated test runner (Bubblewrap)'
WORKER_TOOLS = (DRAFT_TOOL, FILE_TOOL, STATIC_TOOL, ISOLATED_TOOL)
HEAD_TOOLS = ('venture CLI (read)',)
MAX_DYNAMIC_DEPARTMENTS, MAX_DYNAMIC_EMPLOYEES = 13, 44  # Human Resources and Quality come with every project
_OUTPUTS = {'draft/v1', 'file/v1'}


class CompanyError(ValueError):
    pass


def _resolve(raw, root):
    return Path(os.path.expanduser(raw)) if raw.startswith('~/') else root / raw


def _tasks():
    """task_id -> (harness, role) for venture drafts and approved MVP build files."""
    tasks = {t[0]: (t[1], t[2]) for t in venture.TEMPLATE + venture.OPTIONAL}
    tasks.update({t[0]: ('software', t[1]) for t in (*mvp_build.BUILD_TEMPLATE, mvp_build.REPAIR_TASK)})
    return tasks


def load(root=ROOT, path=None):
    data = json.loads(read_regular(path or root / 'config/company.json', 300_000), object_pairs_hook=_unique)
    try:
        validate(data)
    except (KeyError, TypeError, AttributeError) as error:  # a project registry is writable by its session
        raise CompanyError(f'malformed company registry: {type(error).__name__} {error}') from None
    return data


def load_for(ws):
    """Inside a project: that project's own versioned registry; otherwise the read-only master catalog."""
    if (ws.root / 'project.json').is_file():
        return load(ws.root, ws.root / 'skills' / 'company.json')
    return load()


def workflow_roles(ws):
    """Roles declared by this project's dynamic departments, for the workflow validator. Base roles are not listed."""
    if not (ws.root / 'project.json').is_file():
        return {}
    out = {}
    for capability in load_for(ws).get('capabilities', ()):
        department, _, role = capability['id'].partition('/')
        out.setdefault(department, set()).add(role)
    return out


def staff(data):
    return [data['director'], *data['employees']]


def owners(data):
    return {task: e for e in data['employees'] if e.get('status', 'active') == 'active' for task in e.get('tasks', ())}


def _texts(value, label, *, empty=False, cap=200, most=8):
    if (not isinstance(value, list) or len(value) > most or not (value or empty)
            or any(not isinstance(v, str) or not v.strip() or len(v.encode()) > cap or contains_secret(v)
                   or not v.isprintable() for v in value)):
        raise CompanyError(f'{label} must be a list of 1-{most} short texts (up to {cap} bytes) without credentials')


def _validate_departments(data):
    """Base departments keep the legacy shape; dynamic ones must be complete and may only add new roles."""
    from . import deliverables
    departments, capabilities = data['departments'], data.get('capabilities', [])
    if not isinstance(departments, dict) or not BASE_DEPARTMENTS <= set(departments):
        raise CompanyError('the base departments (startup, software, marketing) are always required')
    dynamic = set(departments) - BASE_DEPARTMENTS
    if len(dynamic) > MAX_DYNAMIC_DEPARTMENTS or not all(local_workflow._id(d) for d in dynamic):
        raise CompanyError(f'at most {MAX_DYNAMIC_DEPARTMENTS} dynamic departments with workflow IDs are allowed')
    for name, dept in departments.items():
        keys = {'name', 'head', *DEPARTMENT_LISTS} | ({'origin'} if name in dynamic else set())
        if not isinstance(dept, dict) or set(dept) - keys or not {'name', 'head'} <= set(dept):
            raise CompanyError(f'{name}: missing or unknown department fields')
        if name in dynamic and set(dept) != keys:
            raise CompanyError(f'{name}: a dynamic department needs {sorted(keys - set(dept))}')
        _texts([dept['name']], f'{name}: name', cap=80)
        for key in DEPARTMENT_LISTS:
            if key in dept:
                _texts(dept[key], f'{name}: {key}', empty=key == 'dependencies')
    if not isinstance(capabilities, list):
        raise CompanyError('capabilities must be a list')
    declared = {}
    for row in capabilities:
        if not isinstance(row, dict) or set(row) != {'id', 'outputs', 'deliverable_types'} or not isinstance(row['id'], str):
            raise CompanyError('each capability needs exactly id, outputs and deliverable_types')
        department, _, role = row['id'].partition('/')
        if department not in dynamic or not local_workflow._id(role) or row['id'] in declared:
            raise CompanyError(f'{row["id"]}: a capability must be a new <dynamic department>/<role>')
        outputs, types = row['outputs'], row['deliverable_types']
        if (not isinstance(outputs, list) or not outputs or not all(isinstance(o, str) for o in outputs) or not set(outputs) <= _OUTPUTS
                or not isinstance(types, list) or not all(isinstance(t, str) for t in types)
                or not set(types) <= set(deliverables.TYPES) or bool(types) != ('file/v1' in outputs)):
            raise CompanyError(f'{row["id"]}: outputs are draft/v1 or file/v1, and only file/v1 has known deliverable types')
        declared[row['id']] = row
    if sum(p.get('department') in dynamic or 'origin' in p for p in data['employees']) > MAX_DYNAMIC_EMPLOYEES:
        raise CompanyError(f'at most {MAX_DYNAMIC_EMPLOYEES} dynamic employees are allowed')
    return declared


def _validate_dynamic(person, head):
    if person['model'] != ('director' if head else 'worker'):
        raise CompanyError(f'{person["id"]}: dynamic employees run on the worker model (heads on the director model)')
    if not set(person['tools']) <= set(HEAD_TOOLS if head else WORKER_TOOLS):
        raise CompanyError(f'{person["id"]}: tools must come from {list(WORKER_TOOLS)}')
    if not head and not person.get('capabilities'):
        raise CompanyError(f'{person["id"]}: a dynamic employee needs a declared capability')
    if person.get('tasks'):
        raise CompanyError(f'{person["id"]}: template tasks belong to the base employees')


def validate(data):
    """Reject an incoherent organisation before it can staff a venture."""
    if not isinstance(data, dict) or data.get('version') != 1:
        raise CompanyError('unsupported company registry')
    departments = data['departments']
    declared = _validate_departments(data)
    people = staff(data)
    ids = [p.get('id') for p in people]
    if len(ids) != len(set(ids)) or not all(isinstance(i, str) and _ID.fullmatch(i) for i in ids):
        raise CompanyError('employee IDs must be unique stable slugs')
    by_id = dict(zip(ids, people))
    director = data['director']
    if director['manager'] is not None or director['department'] is not None:
        raise CompanyError('the Director has no manager or department')
    for person in people:
        keys = set(person)
        if not _FIELDS <= keys <= _FIELDS | _OPTIONAL:
            raise CompanyError(f'{person["id"]}: missing or unknown fields {sorted(_FIELDS ^ (keys - _OPTIONAL))}')
        if any(not person[k] for k in ('responsibilities', 'tools', 'quality', 'escalation')):
            raise CompanyError(f'{person["id"]}: responsibilities, tools, quality and escalation are required')
        if set(person['contract']) != {'input', 'output'}:
            raise CompanyError(f'{person["id"]}: contract needs input and output')
        model = data['models'].get(person['model'])
        if model is None or model['provider'] not in _PROVIDERS:
            raise CompanyError(f'{person["id"]}: unknown model or provider')
        unknown = set(person['skills']) - set(data['skills'])
        if unknown:
            raise CompanyError(f'{person["id"]}: unknown skills {sorted(unknown)}')
        if len(person.get('practice', '')) > 220:
            raise CompanyError(f'{person["id"]}: practice must fit one workflow constraint')
        if person is director:
            continue
        if person['department'] not in departments or person['manager'] not in by_id:
            raise CompanyError(f'{person["id"]}: unknown department or manager')
        if person['department'] not in BASE_DEPARTMENTS or 'origin' in person:
            _validate_dynamic(person, departments[person['department']]['head'] == person['id'])
        if 'competencies' in person:
            _texts(person['competencies'], f'{person["id"]}: competencies')
        seen, cursor = set(), person
        while cursor['manager'] is not None:  # every reporting line reaches the Director without cycles
            if cursor['id'] in seen:
                raise CompanyError(f'{person["id"]}: reporting cycle')
            seen.add(cursor['id'])
            cursor = by_id[cursor['manager']]
        if cursor is not director:
            raise CompanyError(f'{person["id"]}: reporting line does not reach the Director')
        capabilities = person.get('capabilities', [])
        for capability in capabilities:
            harness, _, role = capability.partition('/')
            if harness != person['department'] or (role not in local_workflow._ROLES[harness] if harness in BASE_DEPARTMENTS
                                                   else capability not in declared):
                raise CompanyError(f'{person["id"]}: capability must be an existing {person["department"]} role')
        if capabilities and person['model'] != 'worker':
            raise CompanyError(f'{person["id"]}: workflow capabilities run on the local worker model')
        for task in person.get('tasks', ()):
            spec = _tasks().get(task)
            if spec is None or f'{spec[0]}/{spec[1]}' not in capabilities:
                raise CompanyError(f'{person["id"]}: task {task} does not match its capabilities')
    for name, dept in departments.items():
        head = by_id.get(dept['head'])
        if head is None or head['department'] != name or head['manager'] != director['id']:
            raise CompanyError(f'{name}: head must belong to the department and report to the Director')
    counts = {}
    for person in data['employees']:
        if person.get('status', 'active') == 'active':
            for task in person.get('tasks', ()):
                counts[task] = counts.get(task, 0) + 1
    required = {t[0] for t in venture.TEMPLATE} | {t[0] for t in mvp_build.BUILD_TEMPLATE} | {mvp_build.REPAIR_TASK[0]}
    if any(n != 1 for n in counts.values()) or not required <= counts.keys():
        raise CompanyError('every template and build task needs exactly one active owner')
    return True


def verify_skills(data, root=ROOT):
    """A skill is verified only when its pinned SKILL.md digest still matches the installed file."""
    out = {}
    for sid, skill in data['skills'].items():
        path = _resolve(skill['path'], root)
        try:
            digest = sha256(read_regular(path, 1_000_000)).hexdigest()
        except (FileNotFoundError, OSError, ValueError):
            status, digest = 'missing', None
        else:
            status = 'unpinned' if not skill.get('sha256') else 'verified' if skill['sha256'] == digest else 'drift'
        license_path = skill.get('license_path')
        lic = ('present' if license_path and _resolve(license_path, root).is_file() else
               'not-applicable' if skill['license'] == 'internal' else 'unverified')
        out[sid] = {'status': status, 'sha256': digest, 'version': skill['version'], 'license': skill['license'],
                    'license_file': lic, 'source': skill['source']}
    return out


def craft_skills(data, person):
    """What qualifies somebody: a head reviews with the skills of its own department; everybody else only has their own."""
    own = list(person['skills'])
    if person['department'] and data['departments'][person['department']]['head'] == person['id']:
        own += [s for e in data['employees'] if e['department'] == person['department'] for s in e['skills'] if s not in own]
    return list(dict.fromkeys(own))


def effective_skills(data, person):
    """Their craft plus the shared skills available to them. A shared one never counts as a qualification."""
    shared = ['factory/ponytail', 'factory/graphify']
    if person['department'] in (None, 'quality'):
        shared.append('factory/elephant-goldfish')
    if person['department'] in ('startup', 'marketing', 'hr', 'software'):
        shared.append('factory/agent-reach')
    if person['department'] is None:
        shared.append('factory/omniroute')
    return list(dict.fromkeys([*craft_skills(data, person), *(sid for sid in shared if sid in data['skills'])]))


def pin(root=ROOT):
    """Record digests for unpinned skills only; drifted pins need a human review, never a silent re-pin."""
    path = root / 'config/company.json'
    data = load(root, path)
    added = []
    for sid, result in verify_skills(data, root).items():
        if result['status'] == 'unpinned':
            data['skills'][sid]['sha256'] = result['sha256']
            added.append(sid)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')
    return added


def select(data, needs=()):
    """Director's staffing decision: core owners always, optional specialists only for stated needs."""
    needs = set(needs)
    offered = {n for e in data['employees'] for n in e.get('needs', ())}
    if needs - offered:
        raise CompanyError(f'unknown venture needs {sorted(needs - offered)}; available: {sorted(offered)}')
    task_owner = owners(data)
    tasks = [t[0] for t in venture.TEMPLATE]
    for task, *_ in venture.OPTIONAL:
        owner = task_owner.get(task)
        if owner and set(owner.get('needs', ())) & needs:
            tasks.append(task)
    assignments = {task: task_owner[task]['id'] for task in tasks}
    departments = {task_owner[t]['department'] for t in tasks}
    heads = [data['departments'][d]['head'] for d in sorted(departments)]
    return {'needs': sorted(needs), 'tasks': tasks, 'assignments': assignments,
            'employees': [data['director']['id'], *heads, *dict.fromkeys(assignments.values())]}


def _installed(root):
    places = {'repository': root / '.claude/skills', 'agents': root / '.agents/skills',
              'user': Path.home() / '.claude/skills', 'plugins': Path.home() / '.claude/plugins/cache'}
    found = {}
    for name, base in places.items():
        pattern = base.rglob('SKILL.md') if name == 'plugins' else base.glob('*/SKILL.md')  # glob follows skill symlinks
        found[name] = sorted({p.parent.name for p in pattern}) if base.is_dir() else []
    return found


def audit(data, root=ROOT):
    skills = verify_skills(data, root)
    installed = _installed(root)
    active = [e for e in data['employees'] if e.get('status', 'active') == 'active']
    covered = {c for e in data['employees'] for c in e.get('capabilities', ())}
    uncovered = sorted(f'{h}/{r}' for h, roles in local_workflow._ROLES.items() for r in roles if f'{h}/{r}' not in covered)
    gaps = []
    for e in active:
        good = [s for s in craft_skills(data, e) if skills[s]['status'] == 'verified']
        if not good:
            gaps.append({'employee': e['id'], 'gap': 'no verified skill assigned'})
    for sid, result in skills.items():
        if result['status'] != 'verified':
            gaps.append({'skill': sid, 'gap': f'skill {result["status"]}'})
        elif result['license_file'] == 'unverified':
            gaps.append({'skill': sid, 'gap': 'license not verifiable from a local copy'})
    recommendations = []
    for capability in uncovered:
        recommendations.append(f'{capability}: no employee; hire only when a venture needs it (not required for v1).')
    if any('license' in g.get('gap', '') for g in gaps):
        recommendations.append('Find the licence of the skills marked as not verifiable before relying on them commercially.')
    assigned = {s for e in staff(data) for s in e['skills']}
    return {'skills': skills, 'installed_counts': {k: len(v) for k, v in installed.items()},
            'installed_unassigned_sample': sorted(set().union(*map(set, installed.values())) - {s.split('/')[-1] for s in assigned})[:40],
            'uncovered_capabilities': uncovered, 'gaps': gaps, 'recommendations': recommendations,
            'candidates': data.get('candidates', [])}


def _table(head, rows):
    return ('<div class="table-wrap"><table><thead><tr>' + ''.join(f'<th>{escape(h)}</th>' for h in head)
            + '</tr></thead><tbody>' + ''.join('<tr>' + ''.join(f'<td>{c}</td>' for c in row) + '</tr>' for row in rows)
            + '</tbody></table></div>')


def _assignments(ws, slug, data):
    """task or deliverable id -> employee, from the organisation, the staffing record or the template owners."""
    from . import organization
    org = organization.load(ws, slug)
    if org is not None:
        return organization.assignments(org), org
    staffing = venture._dir(ws, slug) / 'staffing.json'
    chosen = json.loads(read_regular(staffing, 64_000))['assignments'] if staffing.exists() else {}
    return {**{task: person['id'] for task, person in owners(data).items()}, **chosen}, None


def _models(ws, data):
    """Model class -> {provider, model}; the active profile of a project wins over the registry defaults."""
    models = dict(data['models'])
    if ws is not None:
        try:
            from . import profiles
        except ImportError:
            return models
        active = profiles.describe(ws)
        models.update({k: {'provider': active[k]['provider'], 'model': active[k]['model']} for k in ('director', 'worker')})
    return models


def _receipts(ws, workflow_id, simulated):
    """Rows of one workflow read straight from its checkpoint: no lock, no founder approval and no side effect,
    so it also works while the runner is busy. Digests must match or the workflow counts as unreadable."""
    folder = venture.workflow_dir(ws, workflow_id, simulated)
    limit = getattr(local_workflow, 'CHECKPOINT_LIMIT', 64_000)
    try:
        state = json.loads(read_regular(folder / 'checkpoint.json', limit), object_pairs_hook=_unique)
        if (sha256(_encode(state['plan'])).hexdigest() != state['plan_sha256'] or state['plan']['workflow_id'] != workflow_id):
            raise CompanyError(f'{workflow_id}: checkpoint digest mismatch')
        rows = []
        for task in state['plan']['tasks']:
            row = {'task_id': task['task_id'], 'harness': task['harness'], 'state': 'pending',
                   **state['records'].get(task['task_id'], {})}
            if row['state'] == 'proposed':
                raw = read_regular(folder / f'{task["task_id"]}-proposal.json', 128_000)
                if sha256(raw).hexdigest() != row['proposal_sha256']:
                    raise CompanyError(f'{task["task_id"]}: proposal digest mismatch')
                row['content_sha256'] = (sha256(json.loads(raw)['content'].encode()).hexdigest()
                                         if task['output_schema'] == 'file/v1' else None)
            rows.append(row)
        pauses = state.get('pauses')
        paused = bool(pauses) and pauses[-1]['task_id'] not in state['records']
        return rows, paused, pauses or []
    except FileNotFoundError:
        return [], False, []
    except (KeyError, TypeError, AttributeError, ValueError) as error:
        raise CompanyError(f'{workflow_id}: unreadable receipts ({error})') from None


_STATES = ('blocked', 'working', 'paused', 'waiting', 'done')  # most urgent first; idle means no work at all


def roster(ws, slug=None, *, simulated=False):
    """Who works here and what they really did: computed from plans and receipts, never from declarations."""
    data = load_for(ws)
    models, skills = _models(ws, data), verify_skills(data, ws.root)
    people = {p['id']: {
        'id': p['id'], 'title': p['title'], 'department': p['department'], 'manager': p['manager'],
        'model': models[p['model']]['model'], 'provider': models[p['model']]['provider'],
        'origin': p.get('origin'), 'capabilities': list(p.get('capabilities', ())), 'tools': list(p['tools']),
        'skills': [{'id': s, 'version': skills[s]['version'], 'status': skills[s]['status']} for s in craft_skills(data, p)],
        'state': 'idle', 'deliverables': [], 'models_used': [],
        'metrics': {'tasks': 0, 'accepted': 0, 'attempts': 0, 'repairs': 0, 'prompt_tokens': 0, 'completion_tokens': 0,
                    'latency_seconds': 0.0}} for p in staff(data)}
    seen = {}
    for name in [slug] if slug else [v['slug'] for v in venture.listing(ws)]:
        state = venture.load(ws, name)
        if state['stage'] in ('created', 'researched'):
            continue
        assigned, org = _assignments(ws, name, data)
        built = {d['id']: d for d in org['deliverables']} if org else {}
        paths = {i: d['path'] for i, d in built.items()} or {t[0]: t[2] for t in (*mvp_build.BUILD_TEMPLATE, mvp_build.REPAIR_TASK)}
        try:
            results = json.loads(read_regular(venture._dir(ws, name) / 'build' / 'results.json', 512_000))
        except (OSError, ValueError):
            results = {}
        levels = {d['id']: d for d in results.get('deliverables', ())} if isinstance(results, dict) else {}
        review = bool(org and org['professional_review'])
        for workflow in (state['workflow_id'], *venture.build_workflows(state)):
            rows, paused, pauses = _receipts(ws, workflow, simulated)
            for made in receipt_rows({'tasks': rows, 'pauses': pauses}):
                person = people.get(assigned.get(made['task_id']))
                if person and made.get('model') and made['model'] not in person['models_used']:
                    person['models_used'].append(made['model'])
            for row in rows:
                person = people.get(assigned.get(row['task_id']))
                if person is None:
                    continue
                now = {'proposed': 'done', 'claimed': 'working', 'blocked': 'blocked'}.get(row['state'], 'paused' if paused else 'waiting')
                seen.setdefault(person['id'], set()).add(now)
                metrics = [a['metrics'] for a in row.get('attempts') or [row] if a.get('metrics')]
                total = person['metrics']
                total['tasks'] += 1
                total['accepted'] += now == 'done'
                total['attempts'] += len(row.get('attempts', ()))
                total['repairs'] += row.get('repair_attempts', 0)
                for key in ('prompt_tokens', 'completion_tokens', 'latency_seconds'):
                    total[key] = round(total[key] + sum(m.get(key, 0) for m in metrics), 3)
                item = row['task_id'].removesuffix('-fix')
                if row['state'] == 'proposed':
                    level = levels.get(item, {})
                    # A level counts only for the exact bytes it was measured on.
                    proven = level.get('level') if row['content_sha256'] and level.get('sha256') == row['content_sha256'] else None
                    person['deliverables'].append({
                        'venture': name, 'task': row['task_id'], 'path': paths.get(item) if row['content_sha256'] else None,
                        'level': proven or 'generated', 'sha256': row['proposal_sha256'], 'needs_professional_review': review,
                        'model': attempt_model((row.get('attempts') or [row])[-1])})
    for eid, states in seen.items():
        people[eid]['state'] = next(s for s in _STATES if s in states)
    return list(people.values())


def _venture_view(ws, slug, data):
    folder = venture._dir(ws, slug)
    state = venture.load(ws, slug)
    plan = json.loads(read_regular(folder / 'plan.json', venture._PLAN_BYTES))
    assignments, _ = _assignments(ws, slug, data)
    usage = json.loads(read_regular(folder / 'usage.json', 256_000)) if (folder / 'usage.json').exists() else None
    trace = json.loads(read_regular(folder / 'traceability.json', 512_000)) if (folder / 'traceability.json').exists() else []
    deliverables = (json.loads(read_regular(folder / 'deliverables.json', 64_000))
                    if (folder / 'deliverables.json').exists() else {'verification': []})
    build_usage = (json.loads(read_regular(folder / 'build/usage.json', 512_000))
                   if (folder / 'build/usage.json').exists() else {})
    build = (json.loads(read_regular(folder / 'build/results.json', 512_000))
             if (folder / 'build/results.json').exists() else None)
    return state, plan, assignments, usage, trace, deliverables, build_usage, build


def usage_by_employee(usage, build_usage, assignments, task_owner):
    """(employee, model) -> measured usage across venture drafts, build files and repairs."""
    rows = {}
    sources = [(usage or {}).get('per_task', [])] + [u.get('per_task', []) for u in (build_usage or {}).values()]
    for per_task in sources:
        for r in per_task:
            employee = assignments.get(r['task_id']) or task_owner[r['task_id']]['id']
            # usage stored before attempts were told apart has no `models`
            models = r['models'] if 'models' in r else {'not recorded': {**r, 'prompt_tokens': r.get('prompt_tokens', 0)}}
            for model, m in models.items():
                agg = rows.setdefault((employee, model), {'prompt': 0, 'completion': 0, 'attempts': 0, 'repairs': 0,
                                                          'latency': 0.0, 'tasks': []})
                agg['prompt'] += m['prompt_tokens']; agg['completion'] += m['completion_tokens']
                agg['attempts'] += m['attempts']; agg['repairs'] += m['repairs']
                agg['latency'] += m.get('latency_seconds', 0.0); agg['tasks'].append(r['task_id'])
    return rows


def _involved(plan, assignments, build):
    """employee -> the tasks and files of one venture they were given."""
    work = [(t['task_id'], assignments.get(t['task_id'])) for t in plan['tasks']]
    work += [(d['id'], d['employee']) for d in (build or {}).get('deliverables', ())]
    work += [(f['task_id'], f['employee']) for f in (build or {}).get('files', ())]
    out = {}
    for item, employee in work:
        if employee and item not in out.setdefault(employee, []):
            out[employee].append(item)
    return out


# What Human Resources writes by itself around a name that somebody chose.
_DEFAULT_TEXT = re.compile(r'(?:Deliver finished work as|Review the work of|Work of) .+')


def _catalogue(text):
    """One text of the registry, escaped: the fixed ones are words of the program, anything else stays as its author wrote it."""
    fixed = ' '.join(text.split()) in words.SPANISH or _DEFAULT_TEXT.fullmatch(text)
    return f'<span>{escape(text)}</span>' if fixed else words.said(escape(text))


def _listed(texts):
    return '; '.join(map(_catalogue, texts))


def _tools(names):
    """A tool is said in words or, when it only has an identifier, shown as one."""
    return '; '.join(_catalogue(n) if ' ' in n else f'<code>{escape(n)}</code>' for n in names)


def render(data, root=ROOT, *, ws=None, slug=None, director=None):
    people = {p['id']: p for p in staff(data)}
    skills = verify_skills(data, root)
    report_audit = audit(data, root)
    models = _models(ws, data)

    kept = lambda text: words.said(escape(text))  # noqa: E731  the registry and the Director wrote these

    named = lambda text: escape(text) if type(words.title(text)) is str else kept(text)  # noqa: E731

    def tree(manager):
        children = [p for p in people.values() if p['manager'] == manager]
        if not children:
            return ''
        return '<ul>' + ''.join(
            f'<li><strong>{named(c["title"])}</strong> <code>{escape(c["id"])}</code> · '
            f'{escape(models[c["model"]]["model"])}{" · gated" if c.get("status") == "gated" else ""}{tree(c["id"])}</li>'
            for c in children) + '</ul>'

    org_chart = (f'<ul><li><strong>{escape(data["director"]["title"])}</strong> <code>{escape(data["director"]["id"])}</code> · '
           f'{escape(models["director"]["model"])}{tree(data["director"]["id"])}</li></ul>')
    idle, involved, venture_view, org = set(), {}, None, None
    if ws is not None and slug is not None:
        venture_view = _venture_view(ws, slug, data)
        plan, assignments, build = venture_view[1], venture_view[2], venture_view[7]
        org = _assignments(ws, slug, data)[1]
        if org:  # deliverables belong to the team before they are built
            planned = {d['id']: d for d in (build or {}).get('deliverables', ())}
            build = {**(build or {}), 'deliverables': [planned.get(d['id'], d) for d in org['deliverables']]}
        involved = _involved(plan, assignments, build)
        idle = set(people) - set(involved) - {data['director']['id']}

    def title(p):
        return named(p['title']) + (' (no work in this venture)' if p['id'] in idle else '')
    inventory = _table(('ID', 'Department', 'Title', 'Manager', 'Model / provider', 'Capability', 'Tools', 'Contract',
                        'Quality', 'Escalation'), [
        (f'<code>{escape(p["id"])}</code>', _catalogue(p['department'] or 'direction'), title(p),
         f'<code>{escape(p["manager"])}</code>' if p['manager'] else '—', escape(f'{models[p["model"]]["model"]} ({models[p["model"]]["provider"]})'),
         f'<code>{escape(", ".join(p["capabilities"]))}</code>' if p.get('capabilities') else
         ('deterministic Python' if p['model'] == 'deterministic' else 'review / direction'), _tools(p['tools']),
         f'{_catalogue(p["contract"]["input"])} → {_catalogue(p["contract"]["output"])}', _listed(p['quality']),
         '; '.join(f'<code>{escape(e)}</code>' for e in p['escalation'])) for p in people.values()])
    competence = _table(('Employee', 'Responsibilities', 'Skill', 'Version', 'Text check', 'Licence', 'Practice'), [
        (f'<code>{escape(p["id"])}</code>', _listed(p['responsibilities']),
         '<br>'.join(f'<code>{escape(s)}</code>' for s in p['skills']) or 'none',
         '<br>'.join(escape(skills[s]['version']) for s in p['skills']) or '—',
         # a pinned text that did not change is not a skill that proved anything
         '<br>'.join(escape('unchanged since pinned' if skills[s]['status'] == 'verified' else skills[s]['status']) for s in p['skills']) or 'gap',
         '<br>'.join(escape(f'{skills[s]["license"]} ({skills[s]["license_file"]})') for s in p['skills']) or '—',
         _catalogue(p['practice']) if p.get('practice') else '—') for p in people.values()])
    hiring = ''.join(f'<li>{escape(r)}</li>' for r in report_audit['recommendations'])
    candidates = _table(('Candidate', 'For', 'Source', 'Licence', 'Covers', 'Dependencies', 'Risks', 'Local-first', 'Decision'), [
        (*(f'<code>{escape(c[k])}</code>' for k in ('id', 'for', 'source')), _catalogue(c['license']), *(_listed(c[k]) for k in ('covers', 'dependencies', 'risks')),
         _catalogue(c['local_first']), _catalogue(c['decision']))
        for c in report_audit['candidates']])
    gaps = ''.join(f'<li>{escape(g.get("employee") or g.get("skill"))}: {escape(g["gap"])}</li>' for g in report_audit['gaps'])
    counts = report_audit['installed_counts']
    skills_audit = (f'<p>Installed SKILL.md files — repository {counts["repository"]}, agents {counts["agents"]}, '
                    f'user {counts["user"]}, plugins {counts["plugins"]}. Assigned to employees: {len(data["skills"])}, '
                    f'unchanged since pinned: {sum(s["status"] == "verified" for s in skills.values())}.</p>'
                    f'<h3>Gaps</h3><ul>{gaps or "<li>None</li>"}</ul>'
                    f'<p>Uncovered workflow capabilities: {escape(", ".join(report_audit["uncovered_capabilities"]) or "none")}.</p>')
    appendix = [('orgchart', 'Organisation chart', org_chart),
                ('inventory', 'Employee inventory', inventory),
                ('competencies', 'Competencies and skills', competence)]
    body = [('summary', 'Summary',
             f'<p>{escape(data["company"])}: {len(data["departments"])} departments, {len(people)} staff '
             f'(1 Director, {len(data["departments"])} heads, {len(people) - 1 - len(data["departments"])} specialists). '
             'Heads review and escalate on the Director model; specialists draft on the active worker model through the existing workflow runner.</p>')]
    if venture_view:
        state, plan, assignments, usage, trace, deliverables, build_usage, build = venture_view
        body.append(('team', f'Team of this venture — {slug}', _table(('Employee', 'Title', 'Department', 'Work'), [
            (f'<code>{escape(eid)}</code>', named(people[eid]['title']), escape(people[eid]['department']),
             escape(', '.join(items))) for eid, items in involved.items() if eid in people])))
        per_task = {r['task_id']: r for r in (usage or {}).get('per_task', [])}
        claims = {}
        for row in trace:
            stats = claims.setdefault(row['task_id'], [0, 0])
            stats[0] += 1
            stats[1] += any(e['url'] != 'founder-idea' for e in row['evidence'])
        rows = []
        for task in plan['tasks']:
            tid = task['task_id']
            u = per_task.get(tid, {})
            rows.append((escape(tid), f'<code>{escape(assignments.get(tid, "?"))}</code>', escape(task['harness']),
                         escape(u.get('state', 'not collected')), str(claims.get(tid, [0, 0])[0]), str(claims.get(tid, [0, 0])[1])))
        custom = (build or {}).get('kind') == 'organization'
        built = {d['id']: d for d in build['deliverables']} if custom else {}
        for d in org['deliverables'] if org else ():
            row = built.get(d['id'])
            level = (row['level'] or row['state']) if row else 'not built'
            review = ' · needs professional review' if org['professional_review'] else ''
            rows.append((escape(d['id']), f'<code>{escape(d["employee"])}</code>', escape(people[d['employee']]['department']),
                         escape(level + review), escape(d['path']), '—'))
        for f in (build or {}).get('files', []):
            rows.append((escape(f['task_id']), f'<code>{escape(f["employee"])}</code>', 'software',
                         escape(f['state']), escape(f['path']), '—'))
        if build and not custom:
            rows.append(('mvp-security-review', '<code>software-security-reviewer</code>', 'software',
                         escape(f'{len(build["security"])} findings'), 'static policy', '—'))
            rows.append(('mvp-isolated-checks', '<code>software-devops-engineer</code>', 'software',
                         escape(build['status']), 'Bubblewrap', '—'))
            if build.get('seo'):
                rows.append(('mvp-seo-audit', '<code>marketing-seo-specialist</code>', 'marketing',
                             escape(f'score {build["seo"]["score"]}'), 'index.html', '—'))
        body.append(('assignments', f'Assigned tasks — {slug}', _table(
            ('Task', 'Employee', 'Department', 'State', 'Claims / output', 'Source-backed'), rows)))
        checks = ''.join(f'<li>{escape(c["check"])}: {"PASS" if c["passed"] else "FAIL"} — {escape(c["detail"])}</li>'
                         for c in deliverables['verification'])
        summary = (state.get('build') or {}).get('summary')
        body.append(('results', 'Results', f'<p>Venture stage {escape(state["stage"])}{escape(": " + summary) if summary else ""}, verification '
                     f'{escape(str(state.get("verification")))}; full report in report.html.</p><ul>{checks or "<li>Not collected</li>"}</ul>'))
        by_employee = usage_by_employee(usage, build_usage, assignments, owners(data))
        departments = {}
        usage_rows = []
        for (emp, model), agg in by_employee.items():
            dept = people[emp]['department']
            d = departments.setdefault(dept, [0, 0, 0])
            d[0] += agg['prompt']; d[1] += agg['completion']; d[2] += agg['latency']
            usage_rows.append((f'<code>{escape(emp)}</code>', escape(dept), escape(model), str(agg['prompt']),
                               str(agg['completion']), str(agg['attempts']), str(agg['repairs']), f'{agg["latency"]:.1f}'))
        worker_out = sum(a['completion'] for a in by_employee.values())
        used = {model for _, model in by_employee} or {models['worker']['model']}
        label = 'Local' if models['worker']['provider'] == 'strata-local' and used == {models['worker']['model']} else 'Worker'
        director_out = 0
        for session in director or ():
            director_out += session.get('output_tokens') or 0
            usage_rows.append((f'<code>{escape(data["director"]["id"])}</code>', 'direction', escape(str(session.get('model'))),
                               str(session.get('input_tokens')), str(session.get('output_tokens')), str(session.get('usage_records')),
                               '—', '—'))
        share = (f'{100 * worker_out / (worker_out + director_out):.1f}%' if director else 'not measured (no Director sessions selected)')
        dept_rows = ''.join(f'<li>{escape(k)}: {v[0]} prompt / {v[1]} completion tokens, {v[2]:.1f} s</li>' for k, v in departments.items())
        body.append(('usage', 'Model usage', _table(('Employee', 'Department', 'Model', 'Prompt / input', 'Completion / output',
                                                     'Attempts / records', 'Repairs', 'Latency s'), usage_rows)
                     + f'<h3>By department (worker models)</h3><ul>{dept_rows}</ul>'
                     + f'<p><strong>{label} generation share</strong> (worker completion tokens ÷ worker + Director output tokens): '
                     f'{escape(share)}. Director rows are observed transcript usage of the selected sessions, not billing, and '
                     'are not attributed to a single venture; cache tokens are excluded.</p>'))
    if ws is not None and (ws.root / 'project.json').is_file():
        from . import hr_report, projects
        project = projects.Project(ws.root, {'id': ws.root.name})
        if (ws.root / 'hr').is_dir():
            body[0] = ('summary', 'Summary', hr_report.conclusion(project) + body[0][2])
        body += hr_report.sections(project)
        built = (venture_view or [None] * 8)[7]
        quality = hr_report.quality_html(ws.root, built) if built else ''
        if quality:
            body.append(('quality', f'Quality control — {slug}', quality))
    body += [*appendix, ('audit', 'Skills audit', skills_audit),
             ('hiring', 'Hiring recommendations', f'<ul>{hiring}</ul>' + candidates)]
    order = ('summary', 'team', 'people', 'results', 'quality', 'comparisons', 'samples', 'technology', 'skill-ranking', 'assignments', 'hr-history', 'usage')
    body.sort(key=lambda row: order.index(row[0]) if row[0] in order else len(order))  # who worked and what came out, before the inventories
    nav = ''.join(f'<li><a href="#{sid}">{escape(title)}</a></li>' for sid, title, _ in body)
    sections = '\n'.join(f'<section id="{sid}"><h2>{escape(title)}</h2>{html}</section>' for sid, title, html in body)
    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<title>{escape(data["company"])} — organisation report</title>
<style>{CSS}{words.CARDS} nav ul ul, main ul ul {{ margin-left: 1.25rem; }} td {{ vertical-align: top; }}</style>
</head>
<body>
<a href="#main">Skip to report</a>
<header><h1>{escape(data["company"])} — organisation report</h1></header>
<nav aria-label="Report sections"><ul>{nav}</ul></nav>
<main id="main">
{sections}
</main>
</body>
</html>
''', [sid for sid, _, _ in body]


def _language(ws, slug):
    """The language of the founder: what the plan says, or else their own words to Human Resources."""
    if ws is None:
        return 'en'
    from . import organization
    slugs = [slug] if slug else [row['slug'] for row in sorted(venture.listing(ws), key=lambda row: row['updated_at'] or '')]
    for name in reversed(slugs):
        org = organization.load(ws, name)
        if org:
            return words.code(org.get('language'), venture.load(ws, name)['idea'])
    ledger = ws.root / 'hr' / 'ledger.json'
    try:
        record = json.loads(read_regular(ledger, 4_000_000))
        said = ' '.join(str(row.get('words') or '') for row in record['requests'])
        named = next((card['sample']['language'] for card in record.get('people', {}).values() if (card.get('sample') or {}).get('language')), None)
    except (OSError, ValueError, KeyError):
        said, named = '', None
    try:
        idea = str(json.loads(read_regular(ws.root / 'project.json', 64_000)).get('idea') or '')
    except (OSError, ValueError):
        idea = ''
    if words.code(None, said) == 'en' and named:  # a sample written by the Director in the founder's language
        return words.code(named)
    return words.code(None, said or ' '.join(venture.load(ws, name)['idea'] for name in slugs) or idea)


def report(data, root=ROOT, *, ws=None, slug=None, director=None):
    html, sections = render(data, root, ws=ws, slug=slug, director=director)
    output = (venture._dir(ws, slug) / 'company.html') if slug else (ws.root if ws else root) / 'ventures' / 'company-report.html'
    language = _language(ws, slug)
    venture._write(output, words.finish(html, language))
    errors, _ = venture.audit_html(output, (), sections, [s for s in sections if s not in ('summary', 'quality', 'skill-ranking', 'samples', 'people')])
    if errors:
        raise CompanyError('company report validation failed: ' + '; '.join(errors[:5]))
    if ws is not None:  # what a reader would stumble on is kept beside the report, as for the report of a venture
        from . import quality
        problems = quality.report_problems(read_regular(output, 4_000_000).decode('utf-8'), language)
        venture._write(output.with_name(f'{output.stem}-check.json'), _encode({'language': language, 'problems': problems}))
    return output


def main(argv=None):
    import argparse
    import sys

    parser = argparse.ArgumentParser(prog='company', description=__doc__, allow_abbrev=False)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('validate', help='Validate the registry and verify skill pins')
    sub.add_parser('audit', help='Skills audit: gaps, licences and hiring recommendations')
    sub.add_parser('guide', help='How the Director designs the organisation of one idea')
    q = sub.add_parser('roster', help='Employees with skills, state, deliverables and metrics from receipts')
    q.add_argument('--venture')
    sub.add_parser('pin', help='Pin digests for unpinned skills only (drift is never re-pinned)')
    q = sub.add_parser('select', help='Preview the Director staffing for given needs')
    q.add_argument('--need', action='append', default=[])
    q = sub.add_parser('report', help='Write the HTML5 organisation report')
    q.add_argument('--venture')
    q.add_argument('--director-sessions', type=int, default=0, choices=range(7))
    parser.add_argument('--legacy-repo', action='store_true', help='Report on pre-project repository ventures')
    opts = parser.parse_args(argv)
    try:
        from . import projects
        if opts.command == 'guide':
            from . import organization
            try:
                project = projects.active(Path.cwd())
            except projects.ProjectError:
                project = None  # the guide itself holds no project data
            print(organization.guide(load_for(project.workspace()) if project else None))
            return 0
        try:
            project = projects.active(Path.cwd())
        except projects.ProjectError as error:
            if opts.command not in ('validate', 'audit', 'select'):  # these only read the company of this code, also from a clone
                raise CompanyError(str(error)) from None
            project = None
        if opts.command == 'pin':
            if project is not None:
                raise CompanyError('the master catalog is a read-only template inside projects')
            out = {'pinned': pin()}
        else:
            ws = project.workspace() if project else None
            data, root = (load_for(ws), ws.root) if project else (load(), ROOT)
            if opts.command == 'validate':
                skills = verify_skills(data, root)
                out = {'valid': True, 'scope': project.id if project else 'master', 'departments': len(data['departments']),
                       'staff': len(staff(data)), 'skills': {s: r['status'] for s, r in skills.items()}}
            elif opts.command == 'audit':
                out = audit(data, root)
            elif opts.command == 'select':
                out = select(data, opts.need)
            elif opts.command == 'roster':
                out = roster(ws or venture.cli_workspace(opts.legacy_repo), opts.venture)
            else:
                ws = ws or venture.cli_workspace(opts.legacy_repo)
                director = None
                if opts.director_sessions:
                    from .model_usage import director_usage
                    config = project.path('.claude-home') if project else Path.home() / '.claude'
                    folder = config / 'projects' / str(ws.root).replace('/', '-')
                    paths = sorted(folder.glob('*.jsonl'), key=lambda p: p.lstat().st_mtime, reverse=True)[:opts.director_sessions]
                    director = director_usage(paths)
                out = {'report': str(report(data, root, ws=ws, slug=opts.venture, director=director).relative_to(ws.root))}
        print(json.dumps(out, indent=2, ensure_ascii=False, sort_keys=True))
        return 0
    except (CompanyError, venture.VentureError, OSError, ValueError) as error:
        print(f'company refused: {error}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
