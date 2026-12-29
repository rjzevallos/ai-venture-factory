"""Human Resources of one project: hire, train, try out, replace and explain, from requests the founder writes in plain words.

The Director turns the words into a profile; Python decides what is admissible and keeps the record in <project>/hr. People
live in the project's own registry, skills come from skill_ranking, samples run on the existing workflow runner and are
judged by somebody else (assessment). Nothing here builds a product, approves one or gives anybody a permission: a profile
only names competencies, programs and deliverable types that the factory already knows. The department itself is permanent.

States of one competency in the record. `missing`: no skill yet. `skill-ready`: it has one that no accepted sample carried. After an
accepted sample: `verified` (all that can work did so in its real tool and the evaluator's checked `applied` rows include this skill),
`applied-not-run` (seen applied, but the sample was only read, at least in part) and `given` (its text was in the task; nobody showed
that it was applied). `cut` on a `skill-ready` one: the sample was accepted but this text did not fit in its task.

A comparison is stored as <project>/hr/comparisons/<id>.json:
  {"version": 1, "id", "project", "employee", "skill": [id, version, sha256], "at", "status": "running"|"done",
   "sample": {objective, deliverables, language?}, "samples": pairs in which both variants completed,
   "pairs": [{"with": VARIANT, "without": VARIANT}],
   "conclusion": {"verdict": "better"|"same"|"worse"|"inconclusive", "why", "samples", "pairs": [verdict of each pair]}}
  VARIANT = {"trial": id in hr/trials, "completed", "skill_in_task": the text was really in the task, "skills": [[id, version, sha256]],
   "status": verdict of the evaluator or null, "scores": {axis: 0-5}, "criteria": {"passed", "total"}, "steps": {"passed", "total"},
   "applied": [{skill, practice, file, fragment}], "tokens": of the author's generations, "seconds": the same, "model", "evaluator"}
The evaluator gets the same criteria, steps and methods for both variants and is never told which one it reads. An `applied` row is only
kept for a text that was in the task of that variant. A comparison is `running` while one of its samples is.

The rule of the conclusion, per pair (with minus without): checks = criteria passed plus steps passed; score = mean of the axes
scored in both. `same`: no check of difference and less than 0.5 points. `better` (`worse`): neither measure is against (for) the skill
and at least 2 checks or 0.5 points are for (against) it. Anything else is `inconclusive`: one check is noise, and so are measures that
disagree, a variant that did not complete, a text that was not where it should be and different numbers of checks. The conclusion is
the verdict all pairs share, otherwise `inconclusive`.
"""

from contextlib import contextmanager
import copy
from datetime import datetime, timezone
import json
import re
import secrets
import shutil

from . import assessment, company, consult, deliverables, local_workflow, organization, product_build, project_skills, skill_acquisition
from . import skill_ranking, toolchains, venture
from .authorization import contains_secret
from .checkpoints import _encode, _locked_directory, _replace_private_record, _unique
from .reporting.validator import read_regular

DEPARTMENT, HEAD = 'hr', 'hr-people-lead'
STATES = ('proposed', 'training', 'trial', 'fit', 'needs-review', 'replaced')
_FILE = 'ledger.json'
_KEY = re.compile(r'[a-z0-9][a-z0-9_-]{0,59}\Z')
_BATCH = 2  # competencies evaluated in one call; the next call continues
MAX_SAMPLE = 6
MAX_REPEATS = 5
_TRIED = ('verified', 'applied-not-run', 'given')  # states that an accepted sample leaves
_NOISE_CHECKS, _NOISE_SCORE = 2, 0.5
_NO_METHOD = 'No method reference for this task.'


class HrError(ValueError):
    pass


def _now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


# --- the record ------------------------------------------------------------------------------------------------

def _load(project):
    try:
        data = json.loads(read_regular(project.path('hr') / _FILE, 2_000_000), object_pairs_hook=_unique)
    except FileNotFoundError:
        return {'version': 1, 'project': project.id, 'requests': [], 'people': {}}
    except ValueError:
        raise HrError('the HR record is not readable') from None
    if not isinstance(data, dict) or data.get('project') != project.id or not isinstance(data.get('people'), dict):
        raise HrError('the HR record belongs to another project')
    return data


@contextmanager
def _change(project):
    """Never held while a model or a download works."""
    with _locked_directory(project.root / 'hr', exclusive=True, create=True) as fd:
        data = _load(project)
        yield data
        _replace_private_record(fd, _FILE, _encode(data))


def _note(ledger, kind, employee, words='', **more):
    """Every request and decision, numbered; the founder's own words when there are some."""
    row = {'n': len(ledger['requests']) + 1, 'at': _now(), 'kind': kind, 'employee': employee, 'words': words, **more}
    ledger['requests'].append(row)
    return row


def _office(project, agent, kind, word=''):
    try:
        from . import floor
        floor.hr_event(project.workspace(), agent, kind, word)
    except Exception:  # an observer never stops the work
        pass


def ensure(project):
    """The permanent department in a project created before it existed. Only this project's registry changes."""
    data = project_skills.load(project)
    if DEPARTMENT in data['departments']:
        return data
    master = company.load()
    data['departments'][DEPARTMENT] = master['departments'][DEPARTMENT]
    data['capabilities'] = [*data.get('capabilities', []), *(c for c in master['capabilities'] if c['id'].startswith(f'{DEPARTMENT}/'))]
    people = [e for e in master['employees'] if e['department'] == DEPARTMENT]
    data['employees'] += people
    for sid in dict.fromkeys(s for person in people for s in person['skills']):
        skill, folder = dict(master['skills'][sid]), project_skills._safe(sid)
        project.path('skills', 'files', folder).mkdir(mode=0o700, parents=True, exist_ok=True)
        shutil.copyfile(company._resolve(skill['path'], company.ROOT), project.path('skills', 'files', folder, 'SKILL.md'))
        data['skills'][sid] = {**skill, 'path': f'skills/files/{folder}/SKILL.md'}
    project_skills._commit(project, data, 'permanent Human Resources department')
    organization._seat(project.workspace(), data)
    return data


# --- profiles --------------------------------------------------------------------------------------------------

def staffing(project_id, staff, requests):
    """Pure proposal: hire, train or reuse, per request. `staff` rows are {id, department, project, verified}."""
    current, seen, out = {}, set(), []
    for person in staff:
        if person.get('project') != project_id or not _KEY.fullmatch(person.get('id') or '') or person['id'] in current:
            raise HrError('invalid employee: another project, a repeated or an unusable id')
        current[person['id']] = person
    for request in requests:
        ident, wanted = request.get('id'), request.get('capabilities')
        if not isinstance(ident, str) or not _KEY.fullmatch(ident) or ident in seen or not isinstance(wanted, list) or not wanted \
                or len(set(wanted)) != len(wanted) or not all(isinstance(c, str) and _KEY.fullmatch(c) for c in wanted):
            raise HrError('invalid request: it needs a unique id and unique competencies')
        seen.add(ident)
        previous = current.get(ident)
        if previous and previous['department'] != request.get('department'):
            raise HrError(f'{ident} already works in another department')
        missing = [c for c in wanted if not previous or c not in previous['verified']]
        out.append({'employee': ident, 'action': 'hire' if previous is None else 'train' if missing else 'reuse',
                    'keep': list(previous['verified']) if previous else [], 'missing': missing})
    return out


def _words(value, label, low=2, high=200, *, empty=False):
    text = ' '.join(value.split()) if isinstance(value, str) else ''
    if empty and not text:
        return ''
    if not low <= len(text.encode()) <= high or not text.isprintable() or contains_secret(text):
        raise HrError(f'{label}: write {low}-{high} bytes of plain text without credentials')
    return text


def _list(value, label, *, most=6, high=160, empty=True):
    if value is None and empty:
        return []
    if not isinstance(value, list) or len(value) > most or not (value or empty):
        raise HrError(f'{label}: write a list of up to {most} short texts')
    return [_words(v, f'{label}[{n}]', high=high) for n, v in enumerate(value)]


def _slug(text, size):
    import unicodedata
    plain = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', plain).strip('-')[:size].strip('-')


def _capabilities(value, *, empty=False):
    if not isinstance(value, list) or len(value) > 6 or not (value or empty):
        raise HrError('capabilities: write 1-6 rows {"name":"2D flight physics","searches":["godot 2d movement","game physics"]}')
    rows, seen = [], set()
    for n, item in enumerate(value):
        item = {'name': item} if isinstance(item, str) else item
        if not isinstance(item, dict) or not set(item) <= {'id', 'name', 'searches'} or 'name' not in item:
            raise HrError(f'capabilities[{n}]: accepted fields are id, name and searches')
        name = _words(item['name'], f'capabilities[{n}].name', high=80)
        ident = item.get('id') or _slug(name, 40)
        if not isinstance(ident, str) or not _KEY.fullmatch(ident) or ident in seen:
            raise HrError(f'capabilities[{n}]: the id must be unique, in lower case, digits and hyphens')
        seen.add(ident)
        rows.append({'id': ident, 'name': name, 'searches': _list(item.get('searches'), f'capabilities[{n}].searches',
                                                                  most=skill_ranking.MAX_QUERIES, high=80)})
    return rows


_PROFILE = {'title', 'capabilities'}
_PROFILE_MORE = {'id', 'department', 'level', 'profile', 'responsibilities', 'programs', 'types', 'practice', 'sample', 'words', 'another'}


def _profile(raw):
    """A checked profile. Unknown fields are refused, so a request cannot smuggle tools, models, paths or permissions."""
    if not isinstance(raw, dict) or not _PROFILE <= set(raw) <= _PROFILE | _PROFILE_MORE:
        unknown = sorted(map(str, set(raw) - _PROFILE - _PROFILE_MORE)) if isinstance(raw, dict) else []
        raise HrError(f'a profile needs {", ".join(sorted(_PROFILE))} and accepts {", ".join(sorted(_PROFILE_MORE))}'
                      + (f'; remove {", ".join(unknown)}' if unknown else ''))
    title = _words(raw['title'], 'title', 3, 80)
    dept = raw.get('department') or title
    dept = {'name': dept} if isinstance(dept, str) else dept
    if not isinstance(dept, dict) or not set(dept) <= {'id', 'name'} or not dept:
        raise HrError('department: write its name, or {"id":"...","name":"..."}')
    name = _words(dept.get('name') or dept['id'], 'department.name', 2, 60)
    types = raw.get('types') or []
    if not isinstance(types, list) or not set(map(str, types)) <= set(deliverables.TYPES):
        raise HrError(f'types: use known deliverable types: {", ".join(deliverables.TYPES)}')
    capabilities = _capabilities(raw['capabilities'])
    return {'id': raw.get('id'), 'title': title, 'department': {'id': dept.get('id') or _slug(name, 24), 'name': name},
            'level': _words(raw.get('level') or 'senior', 'level', 2, 30),
            'profile': _words(raw.get('profile') or title, 'profile', 3, 400),
            'responsibilities': _list(raw.get('responsibilities'), 'responsibilities') or [f'Deliver finished work as {title}'][:1],
            'programs': _list(raw.get('programs'), 'programs', high=60), 'types': list(dict.fromkeys(types)), 'capabilities': capabilities,
            'practice': _words(raw.get('practice') or 'Finish what a customer sees before adding more; check every result in its real tool.',
                               'practice', 20, 220)}


def _similar(data, ledger, profile):
    """People who may already cover the request, so that a synonym does not hire the same specialist twice."""
    def terms(*texts):
        return {w[:6] for w in re.findall(r'[a-z0-9]{3,}', _slug(' '.join(texts), 400).replace('-', ' '))
                if w not in {'senior', 'para', 'con', 'the', 'and', 'for', 'specialist', 'especialista', 'expert', 'experto'}}
    wanted, out = terms(profile['title'], *(c['name'] for c in profile['capabilities'])), []
    for person in data['employees']:
        if person['department'] == DEPARTMENT or person['model'] != 'worker' or person.get('status', 'active') != 'active':
            continue
        known = ledger['people'].get(person['id'], {}).get('capabilities', {})
        have = terms(person['title'], *person.get('competencies', ()), *(c['name'] for c in known.values()))
        same = {c['id'] for c in profile['capabilities']} & set(known)
        if same or (wanted and len(wanted & have) / len(wanted) >= 0.6):
            out.append({'employee': person['id'], 'title': person['title'], 'state': ledger['people'].get(person['id'], {}).get('state')})
    return out


def _allow(data, person, types):
    """Let one employee write these known deliverable types: labels of the registry, not permissions."""
    if person['department'] in company.BASE_DEPARTMENTS:
        if types and organization._role(data, person, 'file/v1', types[0]) is None:
            raise HrError(f'{person["id"]} only writes drafts; hire a specialist who writes files')
        return
    capability = next(c for c in data['capabilities'] if c['id'] == person['capabilities'][0])
    capability['deliverable_types'] = sorted({*capability['deliverable_types'], *types})
    capability['outputs'] = sorted({*capability['outputs'], *(['file/v1'] if types else [])})
    tools = [company.DRAFT_TOOL] if 'draft/v1' in capability['outputs'] else []
    if capability['deliverable_types']:
        tools += [company.FILE_TOOL, company.STATIC_TOOL, company.ISOLATED_TOOL]
    person['tools'] = tools


def _person(data, employee):
    person = next((e for e in data['employees'] if e['id'] == employee), None)
    if person is None or person.get('status', 'active') != 'active' or person['model'] != 'worker':
        names = ', '.join(e['id'] for e in data['employees'] if e['model'] == 'worker' and e.get('status', 'active') == 'active')
        raise HrError(f'there is no active employee {employee!r}; the team is: {names}')
    return person


def hire(project, raw):
    """A new specialist in this project's registry only. Somebody who already covers it is offered first."""
    data, profile = ensure(project), _profile(raw)
    ledger, words = _load(project), _words(raw.get('words') or '', 'words', 2, 600, empty=True)
    if raw.get('another') is not True:
        found = _similar(data, ledger, profile)
        if found:
            return {'status': 'already-employed', 'candidates': found, 'next': 'train one of them for what is missing; use another: true only '
                    'when the founder asks for a second person'}
    dept = profile['department']
    if not local_workflow._id(dept['id']) or dept['id'] == DEPARTMENT:
        raise HrError('department: choose another name with letters')
    ident = profile['id'] or f'{dept["id"]}-{_slug(profile["title"], 47 - len(dept["id"]))}'
    taken = {p['id'] for p in company.staff(data)}
    if profile['id'] is None and ident in taken:
        ident = next(f'{ident[:44]}-{n}' for n in range(2, 99) if f'{ident[:44]}-{n}' not in taken)
    if not isinstance(ident, str) or not company._ID.fullmatch(ident) or ident in taken:
        raise HrError('id: write another lower-case id with hyphens, or leave it out')
    if raw.get('sample') is not None:
        profile['types'] = list(dict.fromkeys([*profile['types'], *_sample_types(raw['sample'])]))
    names = [c['name'] for c in profile['capabilities']]
    origin = data['departments'].get(dept['id'], {}).get('origin', DEPARTMENT)
    if dept['id'] in company.BASE_DEPARTMENTS:
        if dept['id'] != 'software':
            raise HrError('the base departments keep their roles; hire in a department of the craft')
        role, origin = 'implementation', DEPARTMENT
    else:
        role = organization._default_role(ident, dept['id'])
        if dept['id'] not in data['departments']:
            head = f'{dept["id"]}-head'
            data['departments'][dept['id']] = {
                'name': dept['name'], 'head': head, 'origin': DEPARTMENT, 'responsibilities': profile['responsibilities'], 'competencies': names,
                'dependencies': [], 'inputs': ['Founder idea', 'Approved decisions and drafts'],
                'deliverables': [f'Work of {profile["title"]}'], 'acceptance': ['The independent evaluator accepts the result']}
            data['employees'].append({
                'id': head, 'department': dept['id'], 'title': f'Head of {dept["name"]}'[:80], 'manager': data['director']['id'], 'model': 'director',
                'responsibilities': [f'Review the work of {dept["name"]}'], 'skills': [], 'tools': list(company.HEAD_TOOLS),
                'contract': {'input': 'department drafts and deliverables', 'output': 'review notes'},
                'quality': ['Every decision names its evidence'], 'escalation': [data['director']['id']], 'origin': DEPARTMENT})
        capability = f'{dept["id"]}/{role}'
        if not any(c['id'] == capability for c in data['capabilities']):
            data['capabilities'].append({'id': capability, 'outputs': ['draft/v1'], 'deliverable_types': []})
    person = {
        'id': ident, 'department': dept['id'], 'title': profile['title'], 'manager': data['departments'][dept['id']]['head'], 'model': 'worker',
        'responsibilities': profile['responsibilities'], 'competencies': [n[:80] for n in names], 'practice': profile['practice'], 'skills': [],
        'tools': [company.DRAFT_TOOL], 'capabilities': [f'{dept["id"]}/{role}'],
        'contract': {'input': 'idea, approved decisions, dependencies and the text of their skills', 'output': 'drafts and files'},
        'quality': ['Accepted by the independent evaluator on real evidence'], 'escalation': [data['departments'][dept['id']]['head']],
        'origin': origin}
    data['employees'].append(person)
    _allow(data, person, profile['types'])
    try:
        project_skills._commit(project, data, f'HR hires {ident}')
    except company.CompanyError as error:
        raise HrError(str(error)) from None
    with _change(project) as ledger:
        ledger['people'][ident] = {'state': 'proposed', 'hired_at': _now(), 'level': profile['level'], 'profile': profile['profile'],
                                   'programs': profile['programs'], 'trials': [], 'capabilities': {
                                       c['id']: {**c, 'state': 'missing', 'skill': None} for c in profile['capabilities']}}
        if raw.get('sample') is not None:
            ledger['people'][ident]['sample'] = raw['sample']
        _note(ledger, 'hire', ident, words)
    organization._seat(project.workspace(), data)
    _office(project, HEAD, 'hire', ident)
    _office(project, HEAD, 'hired', ident)
    return {'status': 'hired', 'employee': ident, 'department': dept['id'], 'state': 'proposed',
            'missing': [c['id'] for c in profile['capabilities']], 'next': f'train {ident}, then try them out with a sample'}


# --- training --------------------------------------------------------------------------------------------------

def _known(project, ledger, person):
    """The HR card of an employee; people of the base team or of a venture get one the first time HR looks at them."""
    return ledger['people'].setdefault(person['id'], {
        'state': 'proposed', 'hired_at': None, 'level': 'senior', 'profile': person['title'], 'programs': [], 'trials': [],
        'capabilities': {_slug(name, 40): {'id': _slug(name, 40), 'name': name, 'searches': [], 'state': 'missing', 'skill': None}
                         for name in (person.get('competencies') or person['responsibilities'])[:3] if _slug(name, 40)}})


def _searches(ws, person, card, capability, ask):
    """Generic English searches for one competency when nobody wrote them."""
    if capability['searches']:
        return capability['searches']
    prompt = ('Write 4 short searches in English to find published agent skills that teach one competency: craft terms, the program or engine by '
              'name, and a synonym used by practitioners. Generic words only: no product names, people or private data. Return only JSON '
              '{"searches":["..."]}. ' + _encode({'job': person['title'], 'competency': capability['name'], 'programs': card['programs']}).decode())
    text, _ = ask(ws, skill_ranking.SCOUT, 'searches', prompt, role='a senior recruiter of specialists', subject=capability['id'])
    rows = [' '.join(q.split())[:80] for q in consult.answer_object(text).get('searches') or [] if isinstance(q, str)]
    rows = [q for q in rows if skill_acquisition._QUERY.match(q) and '@' not in q and not re.search(r'\d{7,}', q)][:skill_ranking.MAX_QUERIES]
    return rows or [_slug(capability['name'], 60).replace('-', ' ')]


def _give(project, employee, skill, *, drop=()):
    data = project_skills.load(project)
    person = _person(data, employee)
    wanted = [skill, *(s for s in person['skills'] if s != skill and s not in drop)] if skill else [s for s in person['skills'] if s not in drop]
    if wanted != person['skills']:
        person['skills'] = wanted
        project_skills._commit(project, data, f'HR: skills of {employee}')


def _spoken(ws):
    """The language that every consultation of this project is asked to write in; None for English, the language of the prompts."""
    return 'Spanish' if company._language(ws, None) == 'es' else None


def train(project, employee, *, capabilities=None, words='', again=False, change_choice=False, bridge=None, github=skill_ranking.public_github, ask=consult.ask):
    """Give an employee the best-starred skill that fits, for each competency that lacks one (or again for all of them).
    A replaced skill stays assigned until a sample accepts the new one."""
    ws, data = project.workspace(), ensure(project)
    person = _person(data, employee)
    extra = _capabilities(capabilities, empty=True) if capabilities else []
    with _change(project) as ledger:
        card = _known(project, ledger, person)
        for row in extra:
            card['capabilities'][row['id']] = {**card['capabilities'].get(row['id'], {'state': 'missing', 'skill': None}), **row}
        if again:
            for ident in [r['id'] for r in extra] or list(card['capabilities']):
                card['capabilities'][ident]['compare'] = True
        if words or extra or again:
            _note(ledger, 'train', employee, _words(words, 'words', 2, 600, empty=True), capabilities=[r['id'] for r in extra])
        todo = [c for c in card['capabilities'].values() if c['state'] == 'missing' or c.get('compare')]
        card['state'] = 'training' if todo else card['state']
    out = []
    for capability in todo[:_BATCH]:
        _office(project, employee, 'train', capability['id'])
        _office(project, skill_ranking.SCOUT, 'search', capability['id'])
        row = {'capability': capability['id']}
        try:
            queries = _searches(ws, person, card, capability, ask)
            job = {'capability': capability['id'], 'title': person['title'], 'needs': capability['name'], 'programs': card['programs'],
                   **({'language': language} if (language := _spoken(ws)) else {})}
            former = skill_ranking.load(project, capability['evaluation']) if capability.get('evaluation') and not capability.get('compare') else None
            record = skill_ranking.evaluate(project, job, queries, bridge=bridge, github=github, ask=ask, previous=former,
                                            on_step=lambda kind, word: _office(project, skill_ranking.SCOUT, kind, word))
        except consult.ConsultError as error:
            out.append({**row, 'status': 'paused', 'reason': str(error)})
            _office(project, skill_ranking.SCOUT, 'searched', capability['id'])
            break
        winner = record['winner']
        row.update(evaluation=record['id'], ranking=record['status'], found=record['found'], stars=winner and winner['stars'],
                   source=winner and winner['id'], better_waiting=[
                       {'id': r['id'], 'stars': r['stars']} for r in record['ranked'] if (winner is None or r['stars'] > winner['stars'])
                       and any(v['id'] == r['id'] and v.get('founder') for v in record['reviews'])][:3])
        previous, skill = capability.get('skill'), None
        if winner and previous and capability.get('chosen') == 'founder' and not change_choice:
            with _change(project) as ledger:  # said, never replaced
                entry = ledger['people'][employee]['capabilities'][capability['id']]
                entry.update(evaluation=record['id'], alternative={'id': winner['id'], 'stars': winner['stars']})
                entry.pop('compare', None)
            out.append({**row, 'status': 'founder-choice-kept', 'skill': previous})
            _office(project, skill_ranking.SCOUT, 'searched', capability['id'])
            continue
        if winner:
            try:
                got = skill_ranking.install(project, record, employee, bridge=bridge)
                if got['status'] in ('installed', 'assigned'):
                    skill = got['skill']
                    _give(project, employee, skill)
                else:
                    row['reason'] = f'the winner was {got["status"]} at installation'
            except (skill_acquisition.SkillError, skill_ranking.RankingError) as error:
                row['reason'] = str(error)
        with _change(project) as ledger:
            entry = ledger['people'][employee]['capabilities'][capability['id']]
            entry.update(searches=queries, evaluation=record['id'])
            entry.pop('compare', None)
            if skill and skill != previous:
                before = entry['state']
                entry.update(state='skill-ready', skill=skill, source=winner['id'], stars=winner['stars'], stars_at=winner['observed'], chosen='stars')
                if previous:
                    entry.update(previous=previous, previous_state=before)
            row['status'] = (('kept' if skill == previous else 'learned') if skill else 'paused' if record.get('stopped') else
                             'reading' if record['status'] == 'review-required' else 'unfilled')
            if record.get('stopped'):
                row['reason'] = record['stopped']
        out.append(row)
        _office(project, skill_ranking.SCOUT, 'searched', capability['id'])
        if row['status'] == 'paused':
            break
    with _change(project) as ledger:
        card = ledger['people'][employee]
        missing = [c['id'] for c in card['capabilities'].values() if c['state'] == 'missing' or c.get('compare')]
        if not missing and card['state'] == 'training':
            card['state'] = 'trial'
    _office(project, employee, 'trained', employee)
    unfilled = [r['capability'] for r in out if r['status'] == 'unfilled']
    return {'employee': employee, 'state': card['state'], 'competencies': out, 'missing': missing, 'next': (
        'call train again to continue' if [m for m in missing if m not in unfilled] else
        f'write an original method for {", ".join(unfilled)} with company_skills author, or change its searches' if unfilled else
        f'try {employee} out with a sample')}


_GITHUB = re.compile(r'https://github\.com/([A-Za-z0-9][A-Za-z0-9-]{0,38})/([A-Za-z0-9._-]{1,100})(?:/(?:tree|blob)/([^/\s?#]+)/([^\s?#]+))?/?\Z')


def add_skill(project, employee, *, source=None, content=None, capability=None, words='', bridge=None):
    """The skill the founder chose, for the person the founder named. It is never replaced by a ranking nor shown as its winner."""
    data = ensure(project)
    person, ref = _person(data, employee), None
    if (source is None) == (content is None):
        raise HrError('give either a source (GitHub address or owner/repo@skill) or the content of a SKILL.md')
    if source is not None:
        found = _GITHUB.match(source.strip()) if isinstance(source, str) else None
        if found:
            owner, repo, ref, path = found.groups()
            parts = [p for p in (path or '').split('/') if p and p != 'SKILL.md']
            if not parts:
                raise HrError('that address is a whole repository: name the skill, for example owner/repo@skill')
            source = f'{owner}/{repo.removesuffix(".git")}@{parts[-1]}'
        got = skill_acquisition.acquire(project, source, None, employee, bridge=bridge, ref=ref, reference=True)
    else:
        described = skill_acquisition.skill_policy.describe(content) if isinstance(content, str) else {}
        got = skill_acquisition.author(project, _slug(described.get('name') or 'founder-skill', 32) or 'founder-skill', content, employee)
        source = 'file given by the founder'
    ident = _slug(capability or got['skill'], 40)
    with _change(project) as ledger:
        card = _known(project, ledger, person)
        ready = got['status'] in ('installed', 'assigned')
        entry = card['capabilities'].setdefault(ident, {'id': ident, 'name': capability or got['skill'], 'searches': [], 'state': 'missing', 'skill': None})
        if ready:
            previous, before = entry.get('skill'), entry['state']
            entry.update(state='skill-ready', skill=got['skill'], source=source, chosen='founder', stars=None)
            if previous and previous != got['skill']:
                entry.update(previous=previous, previous_state=before)
            card['state'] = 'trial'
        _note(ledger, 'skill', employee, _words(words, 'words', 2, 600, empty=True), skill=got['skill'], source=source, status=got['status'])
    if ready:
        _give(project, employee, got['skill'])
        _office(project, employee, 'train', got['skill'])
    return {**got, 'chosen': 'founder', 'next': f'try {employee} out with a sample' if ready else got.get('next', 'the security policy refused it: see findings')}


def rollback(project, skill, words=''):
    """Put the earlier version of one skill back. Without an earlier version nothing changes: that is `remove`."""
    if not skill_acquisition.has_earlier(project, skill) and skill in skill_acquisition.lock(project)['skills']:
        raise HrError(f'{skill} has no earlier version to go back to, so nothing was changed. Taking it away from those who have it is '
                      f'another operation: hr remove {skill} (company_hr action remove)')
    got = skill_acquisition.rollback(project, skill)
    with _change(project) as ledger:
        for card in ledger['people'].values():
            for entry in card['capabilities'].values():
                if entry.get('skill') == skill and entry['state'] in _TRIED:
                    entry['state'], card['state'] = 'skill-ready', 'trial'  # another text has to prove itself again
        _note(ledger, 'rollback', None, _words(words, 'words', 2, 600, empty=True), skill=skill, version=got['version'])
    return got


def remove(project, skill, words=''):
    """Take one skill away from everybody who has it: no later task gets its text or names it in a receipt."""
    got = skill_acquisition.withdraw(project, skill)
    known = project_skills.load(project)['skills']
    with _change(project) as ledger:
        for card in ledger['people'].values():
            for ident, entry in list(card['capabilities'].items()):
                if entry.get('skill') != skill:
                    continue
                if entry.get('previous') not in known and not entry.get('searches'):
                    del card['capabilities'][ident]  # it only existed because of this skill
                else:
                    before = entry.pop('previous', None)
                    entry.update(state='skill-ready' if before in known else 'missing', skill=before if before in known else None)
                    card['state'] = 'trial' if before in known else 'training'
        _note(ledger, 'remove', None, _words(words, 'words', 2, 600, empty=True), skill=skill)
    return got


# --- samples ---------------------------------------------------------------------------------------------------

def _sample_types(sample):
    rows = sample.get('deliverables') if isinstance(sample, dict) else None
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_SAMPLE:
        raise HrError(f'sample: write objective and 1-{MAX_SAMPLE} deliverables (id, type, path, objective, acceptance, depends_on, play)')
    types = [row.get('type') for row in rows if isinstance(row, dict)]
    if len(types) != len(rows) or not all(isinstance(t, str) and t in deliverables.TYPES for t in types):
        raise HrError(f'sample: use known deliverable types: {", ".join(deliverables.TYPES)}')
    return types


def _sample(data, person, sample, spoken=None):
    if not isinstance(sample, dict) or not {'objective', 'deliverables'} <= set(sample) <= {'objective', 'deliverables', 'language'}:
        raise HrError('sample: write objective and deliverables, and optionally language')
    _sample_types(sample)
    raw = {'product': sample['objective'], 'disciplines': [person['title']], 'reuse': [person['id']], 'departments': [], 'employees': [],
           'tasks': [], 'tool_gaps': [], 'professional_review': False,
           'deliverables': [{'depends_on': [], **row, 'employee': person['id']} for row in sample['deliverables']],
           **({'language': language} if (language := sample.get('language') or spoken) else {})}
    org, problems = organization._normalise(raw, data, sample=True)
    if not any(row.get('play') for row in org['deliverables']) and any(deliverables.TYPES[r['type']].get('played') for r in org['deliverables'] if r['type'] in deliverables.TYPES):
        problems.append('sample: declare `play` steps on the project, page or model, so that its behaviour is measured and not only read')
    if problems:
        raise organization.OrganizationError(problems)
    return org


def _trial(project, ident):
    if not isinstance(ident, str) or not local_workflow._id(ident):
        raise HrError('unknown sample')
    try:
        return json.loads(read_regular(project.path('hr', 'trials', ident, 'trial.json'), 2_000_000), object_pairs_hook=_unique)
    except (OSError, ValueError):
        raise HrError('unknown sample') from None


def require_trial(ws, ident, workflow, plan=None):
    """Authority of the file tasks of one sample. It covers a sample of one employee, never a product: that needs the founder."""
    from . import projects
    trial = _trial(projects.Project(ws.root, {'id': ws.root.name}), ident)
    if workflow not in (f't-{ident}', f'u-{ident}', f'u-{ident}-r2') or trial.get('id') != ident or trial.get('project') != ws.root.name \
            or not 1 <= len(trial['org']['deliverables']) <= MAX_SAMPLE:
        raise HrError('that workflow does not belong to this sample')
    if plan is not None:  # at most what `trial` could have asked for: the declared files of one sample of one employee
        person = _person(company.load_for(ws), trial.get('employee'))
        files = {(row['id'], row['path'], row['type']) for row in trial['org']['deliverables']}
        asked = [(t['task_id'].removesuffix('-fix') if workflow.startswith('u-') else t['task_id'], (t.get('contract') or {}).get('path'),
                  (t.get('contract') or {}).get('type')) for t in plan['tasks'] if isinstance(t, dict) and isinstance(t.get('task_id'), str)]
        if (person['department'] == DEPARTMENT or len(asked) != len(plan['tasks']) or len(set(asked)) != len(asked) or not set(asked) <= files
                or any(t.get('harness') != person['department'] for t in plan['tasks'])
                or (workflow.startswith('t-') and venture._digest(_encode(plan)) != venture._digest(_encode(trial['plan'])))):
            raise HrError('that plan is not the one of this sample')
    return trial


def _tools(org):
    """Install the free tools the sample needs. A tool that cannot be installed is said, not worked around."""
    notes = []
    for adapter in dict.fromkeys(filter(None, (toolchains.for_type(r['type']) for r in org['deliverables']))):
        if adapter.check is not None and toolchains.status(adapter.id)['state'] != toolchains.READY:
            try:
                toolchains.ensure(adapter.id)
            except toolchains.ToolError as error:
                notes.append(str(error))
    return notes


def _planned(project, data, person, sample):
    """The organisation of one sample, once the employee may write its types."""
    types = _sample_types(sample)
    _allow(data, person, types)
    org = _sample(data, person, sample, _spoken(project.workspace()))
    states = skill_acquisition.audit(project)
    if not any(states.get(s) == 'verified' for s in person['skills']):
        raise HrError(f'{person["id"]} has no verified skill yet: train them first')
    project_skills._commit(project, data, f'HR sample of {person["id"]}')
    return org


def _state(ident, org, compared):
    """The workflow runner gives an identical prompt the answer it already had. A variant of a comparison names its own attempt, so
    that it is generated from nothing and no other sample seeds it."""
    return {'slug': ident, 'idea': org['product'] + (f' (independent attempt {ident.rsplit("-", 1)[-1]})' if compared else '')}


def _new_trial(project, data, employee, org, notes, *, former=None, without=None, **more):
    """Plan one sample and write its record. `without` plans it with that skill's text absent; the registry is not touched."""
    ws = project.workspace()
    if without:
        data = copy.deepcopy(data)
        person = _person(data, employee)
        person['skills'] = [s for s in person['skills'] if s != without]
    ident = f'{employee[:22].rstrip("-")}-{secrets.token_hex(3)}'
    try:
        texts = organization.method_texts(ws, data, [employee])
    except venture.VentureError:
        if not without:
            raise
        texts = {employee: (_NO_METHOD, _NO_METHOD)}  # it was their only skill
    state, where = _state(ident, org, 'compare' in more), _where(ident)
    plan, problems, _ = product_build._sized(lambda worker: organization._fitted(
        lambda size, final: product_build._attempt(state, org, data, {}, texts, size, final, worker, where, former or {})), ws)
    if problems:
        raise organization.OrganizationError(problems)
    trial = {'version': 1, 'project': project.id, 'id': ident, 'employee': employee, 'at': _now(), 'status': 'running', 'org': org, 'plan': plan,
             'skills': organization.skill_versions(data, employee), 'notes': notes, **more}
    project.path('hr', 'trials').mkdir(mode=0o700, parents=True, exist_ok=True)
    project.path('hr', 'trials', ident).mkdir(mode=0o700)
    venture._json(project.path('hr', 'trials', ident, 'trial.json'), trial)
    return trial


def _run(project, trial, *, simulated, runner, examine, judge):
    """Start or continue the generation and judgement of one stored sample."""
    from .broker import sandbox_run
    ws, ident, org = project.workspace(), trial['id'], trial['org']
    runner = runner or (lambda app, script, **options: sandbox_run.run(app, script, **options))
    out = product_build.produce(ws, _state(ident, org, 'compare' in trial), org, trial['plan'],
                                lambda *parts: project.path('hr', 'trials', ident, *parts), _where(ident), runner=runner, simulated=simulated,
                                examine=examine, judge=judge or (None if simulated else assessment.judge))
    views = out.pop('views')
    trial['usage'] = {name: venture._usage(view) for name, view in views.items()}
    trial['result'] = {k: out[k] for k in ('status', 'repair', 'deliverables', 'opened', 'quality', 'quality_before', 'problems_before')}
    stopped = venture._halt(views)
    if stopped:
        trial['result']['stopped'] = stopped
    if out['status'] == 'generation-paused' or (out['quality'] or {}).get('reason'):
        trial['status'] = 'running'
        trial['waiting'] = (stopped or {}).get('reason') or out['quality']['reason']
    else:
        trial.pop('waiting', None)
        trial.update(status='passed' if _passed(out) else 'failed', finished_at=_now(), cause=None if _passed(out) else _cause(out, stopped))
    venture._json(project.path('hr', 'trials', ident, 'trial.json'), trial)


def try_out(project, employee, sample=None, *, simulated=False, runner=None, examine=None, judge=None):
    """Start, continue or repeat the practical test of one employee. The sample is made by them, opened in its real tool and
    judged by the evaluator; at most one correction of errors and one of quality. An unfinished test continues without repeating accepted work."""
    data = ensure(project)
    person = _person(data, employee)
    with _change(project) as ledger:
        card = _known(project, ledger, person)
        last = card['trials'][-1] if card['trials'] else None
    trial = _trial(project, last) if last else None
    if trial is None or trial['status'] != 'running' or sample is not None:
        if trial and trial['status'] == 'running':
            raise HrError(f'{employee} has an unfinished sample; continue it without a new one')
        sample = sample or card.get('sample')
        if sample is None:
            raise HrError('there is no sample yet: send one with its objective, deliverables and play steps')
        org = _planned(project, data, person, sample)
        # The last attempt that finished its files: one that was cut short has nothing better to start from.
        base = next((t for t in (_trial(project, i) for i in reversed(card['trials'])) if t['status'] == 'failed'
                     and all(d['level'] for d in t['result']['deliverables'])), None)
        former = _former(project, base, org)
        trial = _new_trial(project, data, employee, org, _tools(org), former=former, **({'improves': base['id']} if former else {}))
        with _change(project) as ledger:
            card = ledger['people'][employee]
            card['trials'].append(trial['id'])
            card.update(state='trial', sample=sample)
            _note(ledger, 'trial', employee, sample=trial['id'])
    _office(project, employee, 'trial', trial['id'])
    _run(project, trial, simulated=simulated, runner=runner, examine=examine, judge=judge)
    if trial['status'] != 'running':
        _conclude(project, employee, trial)
    return summary(trial)


# --- the same sample with and without one skill ------------------------------------------------------------------

def _in_task(plan, skill):
    return f'Method reference from skill {skill} ' in _encode(plan['artifacts']).decode()


def comparisons(project):
    """Every stored comparison, oldest first."""
    folder, out = project.path('hr', 'comparisons'), []
    for path in folder.glob('*.json') if folder.is_dir() else ():
        try:
            out.append(json.loads(read_regular(path, 2_000_000), object_pairs_hook=_unique))
        except (OSError, ValueError):
            continue
    return sorted(out, key=lambda r: (r['at'], r['id']))


def _applied(trial):
    """Applications of a skill whose text really was in that task: the evaluator reads every method, not what one author got."""
    rows = ((trial.get('result') or {}).get('quality') or {}).get('applied') or []
    return [a for a in rows if _in_task(trial['plan'], a['skill'])]


def _running(project, record):
    return any(_trial(project, v['trial'])['status'] == 'running' for pair in record['pairs'] for v in pair.values())


def _measure(trial, skill):
    """What one variant of a comparison shows, from its stored sample."""
    result = trial.get('result') or {}
    quality = result.get('quality') or {}
    steps = [s for report in (result.get('opened') or {}).values() for s in report['steps']]
    criteria = quality.get('criteria') or []
    models = {}
    for usage in (trial.get('usage') or {}).values():
        for model, row in usage['models'].items():
            total = models.setdefault(model, [0, 0.0])
            total[0] += row['prompt_tokens'] + row['completion_tokens']
            total[1] += row['latency_seconds']
    return {'trial': trial['id'], 'completed': trial['status'] != 'running' and quality.get('status') in ('sample-passed', 'revise')
            and all(d['level'] for d in result['deliverables']),
            'skill_in_task': _in_task(trial['plan'], skill), 'skills': trial['skills'], 'status': quality.get('status'),
            'scores': {axis: row['score'] for axis, row in (quality.get('scores') or {}).items()},
            'criteria': {'passed': sum(c['verdict'] == 'pass' for c in criteria), 'total': len(criteria)},
            'steps': {'passed': sum(bool(s['passed']) for s in steps), 'total': len(steps)}, 'applied': _applied(trial),
            'tokens': sum(t for t, _ in models.values()), 'seconds': round(sum(n for _, n in models.values()), 3),
            'model': ', '.join(sorted(models)) or None, 'evaluator': quality.get('model')}


def _pair(pair):
    """(verdict, why) of one sample with and without the skill; the rule is in the module docstring."""
    own, other = pair['with'], pair['without']
    if not (own['completed'] and other['completed']):
        return 'inconclusive', 'a variant did not complete'
    if not own['skill_in_task'] or other['skill_in_task']:
        return 'inconclusive', 'the text of the skill was not where it should be, so this measures nothing'
    if any(own[k]['total'] != other[k]['total'] for k in ('criteria', 'steps')):
        return 'inconclusive', 'the two variants were not measured on the same checks'
    checks = sum(own[k]['passed'] - other[k]['passed'] for k in ('criteria', 'steps'))
    axes = set(own['scores']) & set(other['scores'])
    score = sum(own['scores'][a] - other['scores'][a] for a in axes) / len(axes) if axes else 0
    if not checks and abs(score) < _NOISE_SCORE:
        return 'same', 'no check of difference and less than half a point'
    for verdict, sign in (('better', 1), ('worse', -1)):
        if checks * sign >= 0 and score * sign >= 0 and (checks * sign >= _NOISE_CHECKS or score * sign >= _NOISE_SCORE):
            return verdict, 'the difference is larger than noise'
    return 'inconclusive', 'the difference is within noise or the two measures disagree'


def _conclusion(pairs):
    found = [_pair(p) for p in pairs]
    verdicts = {v for v, _ in found}
    verdict, why = found[0] if len(verdicts) == 1 else ('inconclusive', 'the samples disagree')
    return {'verdict': verdict, 'why': why, 'samples': sum(p['with']['completed'] and p['without']['completed'] for p in pairs),
            'pairs': [v for v, _ in found]}


def compare(project, employee, skill, *, sample=None, repeats=None, words='', simulated=False, runner=None, examine=None, judge=None):
    """The same employee does the same practical sample with their skills and again with one of them absent, both generated fresh.
    It changes neither the card nor the person. An unfinished comparison continues without repeating accepted work."""
    data = ensure(project)
    person = _person(data, employee)
    repeats = 1 if repeats is None else repeats
    if type(repeats) is not int or not 1 <= repeats <= MAX_REPEATS:
        raise HrError(f'repeats: write a number from 1 to {MAX_REPEATS}')
    record = next((r for r in comparisons(project) if r['status'] == 'running' and r['employee'] == employee and r['skill'][0] == skill
                   and _running(project, r)), None)
    if record and sample is not None:
        raise HrError(f'{employee} has an unfinished comparison of {skill}; continue it without a new sample')
    if record is None:
        if skill not in person['skills']:
            raise HrError(f'{employee} does not have the skill {skill!r}; they have: {", ".join(person["skills"]) or "none"}')
        if skill_acquisition.audit(project).get(skill) != 'verified':
            raise HrError(f'{skill} did not pass its security check, so no task may carry it')
        sample = sample or _load(project)['people'].get(employee, {}).get('sample')
        if sample is None:
            raise HrError('there is no sample yet: send one with its objective, deliverables and play steps')
        said = _words(words, 'words', 2, 600, empty=True)
        org = _planned(project, data, person, sample)
        ident = f'{employee[:22].rstrip("-")}-{secrets.token_hex(3)}'
        notes, pairs = _tools(org), []
        for _ in range(repeats):
            pairs.append({name: {'trial': _new_trial(project, data, employee, org, notes, without=without, compare=ident)['id']}
                          for name, without in (('with', None), ('without', skill))})
        record = {'version': 1, 'project': project.id, 'id': ident, 'employee': employee, 'at': _now(), 'status': 'running', 'sample': sample,
                  'skill': next(row for row in organization.skill_versions(data, employee) if row[0] == skill), 'pairs': pairs, 'samples': 0,
                  'conclusion': {'verdict': 'inconclusive', 'why': 'a variant did not complete', 'samples': 0, 'pairs': []}}
        project.path('hr', 'comparisons').mkdir(mode=0o700, parents=True, exist_ok=True)
        venture._json(project.path('hr', 'comparisons', f'{ident}.json'), record)
        with _change(project) as ledger:
            _note(ledger, 'compare', employee, said, skill=skill, comparison=ident)
    _office(project, employee, 'trial', record['id'])
    for pair in record['pairs']:
        for name in ('with', 'without'):
            trial = _trial(project, pair[name]['trial'])
            if trial['status'] == 'running':
                _run(project, trial, simulated=simulated, runner=runner, examine=examine, judge=judge)
            pair[name] = _measure(trial, record['skill'][0])
    record['conclusion'] = _conclusion(record['pairs'])
    record['samples'] = record['conclusion']['samples']
    record['status'] = 'running' if _running(project, record) else 'done'  # a sample that nobody could judge is finished, not pending
    venture._json(project.path('hr', 'comparisons', f'{record["id"]}.json'), record)
    return {'comparison': record['id'], 'employee': employee, 'skill': skill, 'status': record['status'],
            'verdict': record['conclusion']['verdict'], 'why': record['conclusion']['why'], 'samples': record['samples'], 'pairs': record['pairs'],
            **({'next': 'call compare again to continue'} if record['status'] == 'running' else {})}


def _former(project, trial, org):
    """deliverable id -> (previous text, what was not accepted): a new attempt starts from the last one, not from nothing."""
    if trial is None or trial['status'] != 'failed':
        return {}
    product, result, out = project.path('hr', 'trials', trial['id'], 'product'), trial['result'], {}
    ids = {row['path']: row['id'] for row in trial['org']['deliverables']}
    wishes = assessment.fixes(trial['org'], result.get('quality') or {})
    problems = {d['path']: d['problems'] for d in result['deliverables']}
    scores = [f'{axis} {row["score"]} of 5: {row["why"]}' for axis, row in ((result.get('quality') or {}).get('scores') or {}).items()
              if row['score'] < assessment.PASS]
    for row in org['deliverables']:
        try:
            text = read_regular(product / row['path'], 200_000).decode()
        except (OSError, ValueError):
            continue
        if row['path'] in ids and len(text.encode()) <= 64_000:
            notes = [*problems.get(row['path'], []), *wishes.get(ids[row['path']], []), *scores]
            out[row['id']] = (text, '\n'.join(dict.fromkeys(notes)))
    return out


def _where(ident):
    return {'workflow': f't-{ident}', 'repair': f'u-{ident}', 'authority': {'trial': ident}}


def _passed(out):
    """Accepted by the evaluator, opened by its tool and, where steps were declared, with every one of them passed."""
    opened = all(report['status'] == 'completed' for report in out['opened'].values())
    proven = all(d['level'] == 'functionally-verified' for d in out['deliverables'] if deliverables.TYPES[d['type']].get('played'))
    return out['status'] in ('verified', 'static-valid') and opened and proven and (out['quality'] or {}).get('status') == 'sample-passed'


def _cause(out, stopped=None):
    """The one thing to fix first: tool, execution, criterion or competency."""
    if any(report['status'] in ('unavailable', 'blocked') for report in out['opened'].values()):
        return 'tool: ' + '; '.join(r['reason'] for r in out['opened'].values() if r['reason'])
    if stopped:
        return f'execution: the work stopped at {stopped["task_id"]} ({stopped["reason"]}); nothing about its quality is known. Try again'
    if out['status'] in ('generation-incomplete', 'checks-failed', 'tests-failed'):
        return 'execution: the files have errors or failed steps after being corrected'
    if (out['quality'] or {}).get('status') == 'evidence-missing':
        return 'criterion: some criteria cannot be judged from the evidence; write them so that a picture, a step or a file shows them'
    unseen = [c['text'] for c in (out['quality'] or {}).get('criteria', ()) if c['verdict'] == 'no-evidence']
    return ('competency: it works but the evaluator does not accept its quality yet; try again (it improves the same files), train or narrow the profile'
            + (f'. Besides, no step or picture shows: {"; ".join(unseen)[:300]}. Add one that provokes it' if unseen else ''))


def _proof(result):
    """What an accepted sample really proves: that all of it that can work did so in its tool, that a part did, or only that somebody
    read it and agreed. Texts, drawings and data are read in every case."""
    levels = [d['level'] for d in result.get('deliverables', ()) if not str(d.get('type')).startswith(('doc/', 'image/', 'data/'))]
    worked = levels.count('functionally-verified')
    return 'reading' if not worked else 'tool' if worked == len(levels) else 'partly'


_CLAIM = {'tool': 'the sample worked in its real tool', 'partly': 'a part of the sample worked in its real tool and the rest was only read: say which', 'reading': 'the sample was only read: nothing was compiled or run, so say it to the founder with these words'}


def _conclude(project, employee, trial):
    passed, drop, back = trial['status'] == 'passed', [], []
    quality = trial['result'].get('quality') or {}
    applied = {a['skill'] for a in quality.get('applied', ())}
    with _change(project) as ledger:
        card = ledger['people'][employee]
        card['state'] = 'fit' if passed else 'needs-review'
        used = {row[0] for row in trial['skills']}
        for entry in card['capabilities'].values():
            previous = entry.get('previous')
            if passed and entry['skill'] in used:
                entry['cut'] = not _in_task(trial['plan'], entry['skill'])
                if not entry['cut']:  # only what this sample shows about this skill
                    proof = _proof(trial['result'])
                    state = 'given' if entry['skill'] not in applied else 'verified' if proof == 'tool' else 'applied-not-run'
                    entry.pop('verified_at', None)
                    entry.update(state=state, trial=trial['id'], artifact=quality['artifact'], proof=proof,
                                 **({'verified_at': _now()} if state == 'verified' else {}))
                drop += [previous] if previous else []
                entry.pop('previous', None)
            elif not passed and previous and entry['skill'] in used:
                if entry.get('trial'):  # the change did not prove itself: the skill that did stays in charge
                    back.append((entry['skill'], previous))
                    entry.update(skill=previous, state=entry.get('previous_state', 'verified'), refused=entry['skill'])
                else:  # neither has proved anything, so the better one stays
                    drop.append(previous)
                entry.pop('previous')
        kept = {e['skill'] for e in card['capabilities'].values()}
        _note(ledger, 'evaluation', employee, sample=trial['id'], result=trial['status'])
    _give(project, employee, None, drop=[s for s in drop + [new for new, _ in back] if s not in kept])
    _office(project, employee, 'fit' if passed else 'needs-review', trial['id'])


def summary(trial):
    """What the Director tells the founder about one sample."""
    result = trial.get('result') or {}
    quality = result.get('quality') or {}
    return {'employee': trial['employee'], 'sample': trial['id'], 'status': trial['status'], **({'proof': _CLAIM[_proof(result)]} if trial['status'] == 'passed' else {}), **({'waiting': trial['waiting']} if trial.get('waiting') else {}),
            'cause': trial.get('cause'), 'files': [{k: d[k] for k in ('path', 'level', 'problems')} for d in result.get('deliverables', ())],
            'scores': quality.get('scores'), 'scores_before': (result.get('quality_before') or {}).get('scores'),
            'not_accepted': [{'criterion': c['text'], 'why': c['proof']} for c in quality.get('criteria', ()) if c['verdict'] != 'pass'][:6],
            'skills_applied': [{'skill': a['skill'], 'file': a['file']} for a in quality.get('applied', [])], 'folder': f'hr/trials/{trial["id"]}/product', 'notes': trial.get('notes', [])}


# --- replacement and overview ----------------------------------------------------------------------------------

def replace(project, employee, raw):
    """Hire the new specialist, then retire the old one. Work, trials and files of the old one stay on record."""
    data = ensure(project)
    old = _person(data, employee)
    if old['department'] == DEPARTMENT or old.get('tasks'):
        raise HrError('the permanent HR team and the owners of the base template cannot be replaced; hire a specialist beside them')
    new = hire(project, {**raw, 'another': True})
    data = project_skills.load(project)
    _person(data, employee)['status'] = 'inactive'
    project_skills._commit(project, data, f'HR replaces {employee} with {new["employee"]}')
    with _change(project) as ledger:
        _known(project, ledger, old).update(state='replaced', replaced_by=new['employee'])
        ledger['people'][new['employee']]['replaces'] = employee
        _note(ledger, 'replace', new['employee'], replaces=employee)
    organization._seat(project.workspace(), data)
    affected = []
    for row in venture.listing(project.workspace()):
        path = project.path('ventures', row['slug'], 'organization.json')
        if path.is_file() and employee in json.dumps(venture._read(path)):
            affected.append({'venture': row['slug'], 'stage': row['stage']})
    return {**new, 'replaces': employee, 'ventures': affected,
            **({'note': 'a venture that is only researched has to be organised again with the new person'} if affected else {})}


_UPDATABLE = ('title', 'profile', 'level', 'responsibilities', 'programs', 'practice', 'capabilities', 'types')


def update(project, employee, changes, words=''):
    """Change the profile of one employee of this project. New competencies wait for a skill; nothing is removed."""
    data = ensure(project)
    person = _person(data, employee)
    if person['department'] == DEPARTMENT or person.get('tasks'):
        raise HrError('the permanent HR team and the owners of the base template keep their profile; hire a specialist beside them')
    if not isinstance(changes, dict) or not changes or not set(changes) <= set(_UPDATABLE):
        raise HrError(f'write at least one of {", ".join(_UPDATABLE)}; nothing else can change')
    checked = _profile({'title': person['title'], 'capabilities': [person['title'][:80]], **changes})
    said = _words(words, 'words', 2, 600, empty=True)
    for field in ('title', 'responsibilities', 'practice'):
        if field in changes:
            person[field] = checked[field]
    added = checked['capabilities'] if 'capabilities' in changes else []
    if added:
        person['competencies'] = list(dict.fromkeys([*person.get('competencies', ()), *(c['name'][:80] for c in added)]))
    if 'types' in changes:
        _allow(data, person, checked['types'])
    try:
        project_skills._commit(project, data, f'HR updates the profile of {employee}')
    except company.CompanyError as error:
        raise HrError(str(error)) from None
    with _change(project) as ledger:
        card = _known(project, ledger, person)
        card.update({k: checked[k] for k in ('level', 'profile', 'programs') if k in changes})
        for row in added:
            card['capabilities'][row['id']] = {**card['capabilities'].get(row['id'], {'state': 'missing', 'skill': None}), **row}
        if any(c['state'] == 'missing' for c in card['capabilities'].values()) and added:
            card['state'] = 'training'
        _note(ledger, 'update', employee, said, changed=sorted(changes))
    organization._seat(project.workspace(), data)
    return {'status': 'updated', 'employee': employee, 'changed': sorted(changes), 'state': card['state'],
            'next': f'train {employee}' if card['state'] == 'training' else f'try {employee} out with a sample'}


def _discarded(project, capability):
    """The most starred skills that were not chosen for one competency, and why, in the words of the reviewer."""
    try:
        record = skill_ranking.load(project, capability.get('evaluation'))
    except skill_ranking.RankingError:
        return []
    return [{'id': r['id'], 'stars': r['stars'], 'why': r['evidence'][:160]} for r in record['ranked']
            if r['status'] not in ('eligible', 'review-required') and r['evidence']][:3]


def team(project):
    """Who works here, what each one did and what is missing, from records and receipts only."""
    ws, data = project.workspace(), ensure(project)
    ledger, status = _load(project), skill_acquisition.audit(project)
    work = {p['id']: p for p in company.roster(ws)}
    people, gaps = [], []
    for person in data['employees']:
        card = ledger['people'].get(person['id'])
        row = work[person['id']]
        if person.get('status', 'active') != 'active' and not card:
            continue
        capabilities = [{k: c.get(k) for k in ('id', 'name', 'state', 'skill', 'source', 'stars', 'stars_at', 'chosen', 'alternative', 'cut') if c.get(k)
                         is not None}
                        | {'state': c['state'], 'skill': c.get('skill'), 'discarded': _discarded(project, c)}
                        | ({'proof': c.get('proof') or _proof(_trial(project, c['trial'])['result'])} if c['state'] in _TRIED and c.get('trial') else {}) for c in (card or {}).get('capabilities', {}).values()]
        people.append({'id': person['id'], 'title': person['title'], 'department': person['department'],
                       'state': (card or {}).get('state') or ('permanent' if person['department'] == DEPARTMENT else 'base team'),
                       'capabilities': capabilities, 'skills': [{'id': s, 'status': status.get(s)} for s in person['skills']],
                       'trials': [{k: summary(_trial(project, t))[k] for k in ('sample', 'status', 'scores')} for t in (card or {}).get('trials', ())],
                       'work': row['metrics']['tasks'], 'accepted': row['metrics']['accepted'], 'models': row['models_used']})
        if card and card['state'] != 'replaced':
            gaps += [{'employee': person['id'], 'missing': c['name'], 'why': 'no skill yet'} for c in capabilities if c['state'] == 'missing']
            if card['state'] == 'fit' and any(c.get('proof') in ('reading', 'partly') for c in capabilities):
                gaps.append({'employee': person['id'], 'missing': 'a test in the real tool', 'why': 'the sample was only read, at least in part: the program is not here'})
            if card['state'] == 'needs-review' and card['trials']:
                gaps.append({'employee': person['id'], 'missing': 'an accepted sample', 'why': _trial(project, card['trials'][-1]).get('cause')})
            elif card['state'] == 'trial':
                gaps.append({'employee': person['id'], 'missing': 'a practical test', 'why': 'trained but not tried out'})
    waiting = [{k: row.get(k) for k in ('skill', 'source', 'employee')} for row in skill_acquisition.pending(project)]
    return {'project': project.id, 'people': people, 'gaps': gaps, 'skills_waiting_for_the_founder': waiting}


def sample_guide():
    return SAMPLE


SAMPLE = {
    'title': 'Senior 2D flight designer', 'department': 'Game studio', 'level': 'senior',
    'profile': 'Designs flight that feels heavy and responsive with keyboard and gamepad',
    'responsibilities': ['Flight model, controls and visual reaction of the ship'], 'programs': ['Godot 4'],
    'capabilities': [{'name': '2D flight physics in Godot', 'searches': ['godot 2d movement', 'godot physics', 'game feel']}],
    'practice': 'Tune acceleration, drag and turn together, and answer every input with something visible within 0.1 s.',
    'words': 'RRHH, contrata un disenador senior de vuelo 2D',
    'sample': {'objective': 'One playable screen: a ship that turns, accelerates, brakes, crashes and starts again', 'language': 'Spanish', 'deliverables': [
        {'id': 'ship', 'type': 'godot/script', 'path': 'ship.gd', 'objective': 'Flight with inertia, exhaust, collision and restart of the ship.',
         'acceptance': ['The exhaust shows when the ship accelerates.']},
        {'id': 'main', 'type': 'godot/scene', 'path': 'main.tscn', 'objective': 'Scene with the ship in group player, asteroids, camera and controls help.',
         'acceptance': ['The ship can be told apart from the background at a glance.'], 'depends_on': ['ship']},
        {'id': 'project', 'type': 'godot/project', 'path': 'project.godot', 'objective': 'Project settings with keyboard and gamepad actions.',
         'acceptance': ['Every action works with keyboard and gamepad.'], 'depends_on': ['main'],
         'play': [{'id': 'accelerate', 'press': ['thrust'], 'seconds': 1, 'target': 'player', 'property': 'velocity', 'expect': 'increases'},
                  {'id': 'gamepad', 'pad': [{'axis': 0, 'value': 1}], 'seconds': 0.5, 'target': 'player', 'property': 'rotation', 'expect': 'changes'},
                  {'id': 'restart', 'press': ['restart'], 'seconds': 0.3, 'target': 'player', 'property': 'position', 'expect': 'returns', 'tolerance': 40}]}]},
}


# --- entry points ----------------------------------------------------------------------------------------------

def guide():
    """What the Director reads before talking about people, skills or tools."""
    from . import platforms
    tools = '; '.join(f'{t["id"]} ({t["state"]})' for t in toolchains.survey()['tools'])
    return f'''# Human Resources and technology

The founder writes in plain language and never sees ids or commands. You turn the words into one call of `company_hr`;
Python validates, searches, installs, tests and records. Hiring or training never starts a venture nor a build. For a small doubt take
the best justified option and say which one; ask only when the request cannot be understood.

## What the founder may say
- "contrata un ...": `hire`, then `train` until nothing is missing, then `trial`. Tell the result with its pictures.
- "forma a ... en ..., compara sus skills con las mejores": `train` with `capabilities` and `again: true`.
- "anade esta skill a ...": `skill` with the address, owner/repo@skill or the text of the file. Use exactly what they chose, even if
  the ranking prefers another; mention the better-starred alternative afterwards, never replace theirs.
- "que equipo tengo, que ha hecho cada uno y que falta": `team`. "sustituye a ...": `replace`. "cambia su perfil": `update`.
  "vuelve a la version anterior": `rollback`. "quitale esa skill": `remove`. "sirve de algo esa skill?": `compare`.
- "que plataforma conviene y por que": `platform`. "que herramientas hay": `tools`.

## Actions of company_hr
- `hire` {{"profile":{{...}}}}: fields of the example below. If `already-employed` comes back, train that person instead; `another: true` only
  when the founder asked for a second one. Put the founder's sentence in `words`.
- `train` {{"employee","capabilities"?,"again"?,"words"?,"change_choice"?}} (`change_choice: true` only when the founder says so: otherwise a skill they
  chose is kept and the better one is only told): searches this project and skills.sh, ranks by real GitHub stars, reads candidates at one commit
  and installs the best-starred one that fits. It does two competencies per call: repeat while something is missing. When it is
  `unfilled`, author an original method with `company_skills`. `better_waiting` lists better-starred skills that only the founder can accept.
- `skill` {{"employee","source"|"content","capability"?,"words"?}}. `rollback` {{"skill"}}: its earlier version; refused when there is none.
  `remove` {{"skill"}}: everybody loses it, and no later task gets its text.
- `compare` {{"employee","skill","repeats"?,"sample"?}}: the same sample with that skill and without it, judged the same way. Tell `verdict`
  (better, same, worse or inconclusive) with the number of samples; never say that a skill helps without it. One sample is weak evidence.
- `update` {{"employee","profile"}}: only the fields that change (title, profile, level, responsibilities, programs, practice, capabilities, types).
- `trial` {{"employee","sample"?}}: the employee makes a small representative sample; it is opened in its real tool, played and judged by
  another person with pictures; one correction of errors and one of quality. The same call without `sample` continues it, or tries again improving the files that were not
  accepted; send the sample again to add a missing step or criterion. A pass qualifies the sample, not a product.
- `replace` {{"employee","profile"}}; `team` {{}}; `tools` {{}}; `install` {{"tool"}}.
- `platform` {{"subject","decision"}}: subject is the venture slug, or a short name when they only ask. Required before `venture organize`.

## Choosing the technology
Start from where the customer opens, holds or installs the product, and compare what professionals of that craft use for it. Weights are yours,
for this product: {', '.join(platforms.CRITERIA)}. Scores 0-5 with a checkable reason; hard constraints are `blockers`. Python adds the
state of this machine. A web page or a script is only right when it is the best answer for the customer: a list with nothing else is refused
unless `why_nothing_native` convinces. The language of the factory is irrelevant.
Tools now: {tools}.
decision = {{"product","destination","weights":{{"destination":5,"fidelity":4}},"options":[{{"id","name","tool"?,"language","types":[deliverable types],
"scores":{{...}},"blockers":[],"proof","cost","risks":[]}}],"small_test"?}}

## Samples and `play`
`play` proves behaviour in the real tool, so write it before the files exist and never ask the author for it.
- godot/project and web/html-app: steps {{"id","press":[actions or keys],"seconds","target","property","expect","value"?}}. `expect`: {', '.join(toolchains.EXPECT)}.
  Without target the picture is compared. Godot targets are node groups (`player`) and properties (`position:x`, `velocity`, `rotation`, `text`), and `pad`
  presses a gamepad: {{"button":0}} or {{"axis":0,"value":1}}. Web targets are CSS selectors with `text`, `value`, `visible` or `count`, plus `click` and
  `type`: {{"selector","text"}}, and `reload`: true, that loads the page again before it looks at the target.
- service/python-app: requests {{"id","account":"one","request":"POST /api/...","send":{{}},"status":201,"has":"text","lacks":"text"}} and
  {{"id","restart":true}}. `{{id}}` in a path is the id of the last answer 201. A second account that `lacks` what the first one saved (or `has` it, when the product
  shares it with everybody) and a restart followed by a `has` are obligatory. Write one refused request too (400 or 409).
- cad/openscad: play is the size {{"x":40,"y":20,"z":5,"tolerance":0.2}} in millimetres.
Write titles, competencies, objectives and criteria in the language of the founder, who reads them in the report; only `searches` go in English.
A sample shows the hard part of the job in 1-{MAX_SAMPLE} files. Criteria must be visible in a picture, a step or a file.

## Example of `profile` for hire
{json.dumps(SAMPLE, ensure_ascii=False, separators=(',', ':'))}
'''


_ACTIONS = {'guide': (set(), set()), 'team': (set(), set()), 'tools': (set(), set()), 'install': ({'tool'}, set()),
            'hire': ({'profile'}, {'words'}), 'train': ({'employee'}, {'capabilities', 'again', 'words', 'change_choice'}),
            'skill': ({'employee'}, {'source', 'content', 'capability', 'words'}), 'rollback': ({'skill'}, {'words'}),
            'trial': ({'employee'}, {'sample'}), 'replace': ({'employee', 'profile'}, {'words'}), 'platform': ({'subject', 'decision'}, set()),
            'remove': ({'skill'}, {'words'}), 'compare': ({'employee', 'skill'}, {'repeats', 'sample', 'words'}),
            'update': ({'employee', 'profile'}, {'words'})}


def tool(project, request):
    """The MCP tool company_hr. It hires, trains and tests inside one project; approvals stay with the founder."""
    from . import platforms
    action = request.get('action') if isinstance(request, dict) else None
    if not isinstance(action, str) or action not in _ACTIONS:
        raise HrError(f'action must be one of {", ".join(_ACTIONS)}')
    required, optional = _ACTIONS[action]
    given = {k: v for k, v in request.items() if k != 'action'}
    if not required <= set(given) <= required | optional:
        raise HrError(f'{action} needs {sorted(required)} and accepts {sorted(optional)}')
    if action != 'update' and given.get('words') and isinstance(given.get('profile'), dict):
        given['profile'] = {'words': given['words'], **given['profile']}
    if action == 'guide':
        return {'guide': guide()}
    if action == 'team':
        return team(project)
    if action == 'tools':
        return toolchains.survey()
    if action == 'install':
        _office(project, 'hr-tooling-architect', 'install', str(given['tool'])[:40])
        try:
            return {'installed': toolchains.ensure(given['tool'])}
        finally:
            _office(project, 'hr-tooling-architect', 'installed', str(given['tool'])[:40])
    if action == 'hire':
        return hire(project, given['profile'])
    if action == 'train':
        return train(project, given['employee'], capabilities=given.get('capabilities'), again=given.get('again') is True, words=given.get('words', ''),
                     change_choice=given.get('change_choice') is True)
    if action == 'skill':
        return add_skill(project, given['employee'], source=given.get('source'), content=given.get('content'), capability=given.get('capability'),
                         words=given.get('words', ''))
    if action == 'rollback':
        return rollback(project, given['skill'], given.get('words', ''))
    if action == 'trial':
        return try_out(project, given['employee'], given.get('sample'))
    if action == 'replace':
        return replace(project, given['employee'], given['profile'])
    if action == 'remove':
        return remove(project, given['skill'], given.get('words', ''))
    if action == 'compare':
        return compare(project, given['employee'], given['skill'], sample=given.get('sample'), repeats=given.get('repeats'), words=given.get('words', ''))
    if action == 'update':
        return update(project, given['employee'], given['profile'], given.get('words', ''))
    _office(project, 'hr-tooling-architect', 'compare', str(given['subject'])[:40])
    ensure(project)
    record = platforms.decide(project, given['subject'], given['decision'])
    _office(project, 'hr-tooling-architect', 'compared', str(given['subject'])[:40])
    return {k: record[k] for k in ('subject', 'recommended', 'installed', 'machine') if k in record} | {'ranked': [
        {k: o[k] for k in ('id', 'name', 'score', 'blockers', 'cost', 'types')} for o in record['ranked']]}


def main(argv=None):
    import argparse
    import sys
    from pathlib import Path

    parser = argparse.ArgumentParser(prog='hr', description=__doc__.partition('\n\nStates of')[0], allow_abbrev=False)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('guide', help='How requests in plain words become profiles, training, samples and platform decisions')
    sub.add_parser('team', help='Who works here, what each one did and what is missing')
    sub.add_parser('tools', help='Professional tools of this machine and what can be installed')
    q = sub.add_parser('tool', help='Install one free tool from its official source')
    q.add_argument('verb', choices=['install'])
    q.add_argument('name')
    q = sub.add_parser('ask', help='One company_hr action as JSON on stdin, for example {"action":"team"}')
    q = sub.add_parser('train', help='Continue the training of one employee')
    q.add_argument('employee')
    q.add_argument('--again', action='store_true', help='Compare the skills they have with the best available now')
    q = sub.add_parser('trial', help='Start or continue the practical test of one employee')
    q.add_argument('employee')
    q = sub.add_parser('rollback', help='Put the previous version of one skill back; refused when it has none (see remove)')
    q.add_argument('skill')
    q = sub.add_parser('remove', help='Take one skill away from everybody who has it')
    q.add_argument('skill')
    q = sub.add_parser('compare', help='The same practical sample with one skill and without it, to see whether the skill helps')
    q.add_argument('employee')
    q.add_argument('--skill', required=True)
    q.add_argument('--repeats', type=int, default=1, help=f'Pairs of samples, 1 to {MAX_REPEATS}; more samples, stronger conclusion')
    sub.add_parser('report', help='Write the HTML5 report of the company with its Human Resources')
    opts = parser.parse_args(argv)
    try:
        from . import projects
        project = projects.active(Path.cwd())
        if opts.command == 'guide':
            print(guide())
            return 0
        if opts.command == 'tools':
            out = toolchains.survey()
        elif opts.command == 'tool':
            out = {'installed': toolchains.ensure(opts.name)}
        elif project is None:
            raise HrError('open a project first: Human Resources belongs to one project')
        elif opts.command == 'ask':
            raw = sys.stdin.buffer.read(200_001)
            if len(raw) > 200_000:
                raise HrError('the request is too large')
            out = tool(project, json.loads(raw, object_pairs_hook=_unique))
        elif opts.command == 'report':
            data = ensure(project)
            out = {'report': str(company.report(data, project.root, ws=project.workspace()).relative_to(project.root))}
        else:
            out = tool(project, {'action': opts.command, **{k: v for k, v in vars(opts).items() if k != 'command'}}
                       if opts.command != 'team' else {'action': 'team'})
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0
    except (ValueError, OSError) as error:
        print(f'hr refused: {error}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
