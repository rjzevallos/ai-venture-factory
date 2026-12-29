"""Approved MVP build: the worker writes files through the existing workflow runner; Python assembles,
reviews statically and runs the functional checks only inside the verified isolation.

Stages: plan (b-<slug>) -> file/v1 tasks -> assemble -> security scan -> isolated checks
-> at most one repair of domain.py (f-<slug>) -> results.json. Nothing is published or deployed.
"""

import json
from pathlib import Path
import re
import shutil

from . import local_workflow, seo_audit
from .checkpoints import _encode
from .reporting.validator import read_regular

TEMPLATE_DIR = Path(__file__).with_name('mvp_template')
_CONTEXT, _OUTPUT = 8192, 2048
BUILD_TEMPLATE = (
    # task_id, role, file, dependencies, artifacts, objective
    ('mvp-spec', 'architecture', 'api_spec.json', (), ('idea', 'requirements', 'technical'),
     'Design the MVP API contract: the smallest set of functions that satisfies the requirements, with fictional sample data.'),
    ('mvp-backend', 'implementation', 'domain.py', ('mvp-spec',), ('requirements',),
     'Implement the MVP domain logic for every function in the API spec.'),
    ('mvp-frontend', 'implementation', 'index.html', ('mvp-spec',), ('idea',),
     'Build the single-page MVP interface that calls every API function.'),
    ('mvp-tests', 'tests', 'test_domain.py', ('mvp-spec',), ('requirements',),
     'Write functional unit tests for every API function, one per requirement plus an edge case.'),
)
REPAIR_TASK = ('mvp-backend-fix', 'implementation', 'domain.py',
               'Fix domain.py so the failing functional checks pass; keep every function name and signature.')


def _bounded(lines, limit):
    out, size = [], 0
    for line in lines:
        size += len(line.encode()) + 1
        if size > limit:
            break
        out.append(line)
    return '\n'.join(out)


def _claims(path):
    return [re.sub(r'\s*\[[^\]]*\]$', '', line[2:]).strip() for line in path.read_text().splitlines() if line.startswith('- ')]


def _artifact(text):
    from hashlib import sha256
    return {'text': text, 'sha256': sha256(text.encode()).hexdigest()}


def build_plan(ws, slug, folder, idea, owners):
    requirements = _bounded([f'R{i}: {c}' for i, c in enumerate(_claims(folder / 'requirements.md'), 1)], 1700)
    technical = _bounded(_claims(folder / 'technical-proposal.md'), 1300)
    artifacts = {'idea': _artifact(f'Founder business idea: {idea}'),
                 'requirements': _artifact(f'Approved MVP requirements:\n{requirements}'),
                 'technical': _artifact(f'Approved technical proposal:\n{technical}')}
    tasks = []
    for task_id, role, path, deps, inputs, objective in BUILD_TEMPLATE:
        practice = owners[task_id].get('practice')
        tasks.append(_task(f'b-{slug}', task_id, role, path, deps, list(inputs), objective,
                           [f'Professional practice: {practice}'] if practice else []))
    plan = {'version': 1, 'synthetic': True, 'workflow_id': f'b-{slug}', 'venture_approval': slug,
            'artifacts': artifacts, 'tasks': tasks}
    _fit(plan)
    local_workflow._parse(ws, plan)
    return plan


def _task(workflow_id, task_id, role, path, deps, inputs, objective, extra):
    return {'task_id': task_id, 'workflow_id': workflow_id, 'harness': 'software', 'role': role, 'objective': objective,
            'input_artifacts': inputs, 'evidence_references': inputs, 'dependencies': list(deps),
            'constraints': ['Use only the supplied requirements, files and data; invent no external services.',
                            'Keep everything local: no network, credentials, telemetry or external URLs.', *extra],
            'output_schema': 'file/v1', 'acceptance_criteria': ['The file satisfies the stated contract exactly.'],
            'context_budget': _CONTEXT, 'output_budget': _OUTPUT, 'repair_budget': 1,
            'escalation_policy': 'persist-only', 'contract': {'path': path}}


def _fit(plan):
    """Reject a plan whose worst-case prompt cannot fit the worker's context, before any inference."""
    by_id = {t['task_id']: t for t in plan['tasks']}
    for task in plan['tasks']:
        files = {d: 'x' * local_workflow.FILE_RULES[by_id[d]['contract']['path']][0] for d in task['dependencies']}
        local_workflow._file_context(task, plan, files)
    if len(_encode(plan)) > 14_000:
        raise ValueError('build plan exceeds the workflow byte limit')


def repair_plan(ws, slug, domain, failures, owner):
    chunks, rest = {}, domain
    for n in range(1, 3):
        piece = rest.encode()[:2400].decode('utf-8', 'ignore')
        if not piece:
            break
        chunks[f'domain-{n}'] = _artifact(f'Current domain.py part {n}:\n{piece}')
        rest = rest[len(piece):]
    if rest:
        raise ValueError('domain.py too large for a bounded repair')
    chunks['failures'] = _artifact('Failing functional checks:\n' + failures[:900])
    practice = owner.get('practice')
    task = _task(f'f-{slug}', REPAIR_TASK[0], REPAIR_TASK[1], REPAIR_TASK[2], (), sorted(chunks), REPAIR_TASK[3],
                 [f'Professional practice: {practice}'] if practice else [])
    plan = {'version': 1, 'synthetic': True, 'workflow_id': f'f-{slug}', 'venture_approval': slug,
            'artifacts': chunks, 'tasks': [task]}
    _fit(plan)
    local_workflow._parse(ws, plan)
    return plan


def drive(ws, plan, *, simulated=False, max_calls=12):
    """Start or resume one build workflow on the existing runner; never replays a terminal attempt."""
    root = ws.root / '.aifactory-runs/local-workflows' / ('mock' if simulated else 'live') / plan['workflow_id']
    action = {'action': 'resume', 'workflow_id': plan['workflow_id']} if (root / 'checkpoint.json').exists() \
        else {'action': 'start', 'plan': plan}
    view = local_workflow.run_workflow(ws, action, simulated=simulated)
    for _ in range(max_calls):
        if view['state'] != 'pending':
            break
        following = local_workflow.run_workflow(ws, {'action': 'resume', 'workflow_id': plan['workflow_id']}, simulated=simulated)
        if following == view:
            break
        view = following
    return view


def files_of(ws, view):
    out = {}
    for row in view['tasks']:
        if row.get('state') == 'proposed':
            payload = json.loads(read_regular(ws.root / row['artifact'], 128_000))
            out[payload['path']] = payload['content']
    return out


def assemble(app, files):
    if app.exists():
        shutil.rmtree(app)
    app.mkdir(parents=True)
    for name in ('server.py', 'run_checks.py'):
        shutil.copyfile(TEMPLATE_DIR / name, app / name)
    spec = json.loads(files['api_spec.json'])
    (app / 'spec.py').write_text('import json\n\nSPEC = json.loads(' + repr(json.dumps(spec, ensure_ascii=False)) + ')\n')
    for name in ('api_spec.json', 'domain.py', 'index.html', 'test_domain.py'):
        (app / name).write_text(files[name])
    for path in app.iterdir():
        path.chmod(0o444)


def security_review(files):
    """Security Reviewer (deterministic): re-apply the static policy and flag risky front-end patterns."""
    findings = []
    for name, content in files.items():
        try:
            local_workflow._validated_file(content if name == 'api_spec.json' else f'```\n{content}\n```', name,
                                           files.get('api_spec.json'))
        except local_workflow._DraftRejected as error:
            findings.append({'file': name, 'severity': 'high', 'finding': str(error)})
    page = files.get('index.html', '')
    if re.search(r'\.innerHTML\s*=|document\.write\(', page):
        findings.append({'file': 'index.html', 'severity': 'medium', 'finding': 'innerHTML/document.write rendering (XSS risk)'})
    return findings


def checks_passed(result):
    try:
        report = json.loads(result.get('stdout') or '{}')
    except ValueError:
        return False, None
    unit, smoke = report.get('unit') or {}, report.get('smoke') or []
    ok = (result.get('status') == 'completed' and result.get('exit_code') == 0 and unit.get('passed') is True
          and unit.get('run', 0) > 0 and smoke and all(s.get('passed') for s in smoke))
    return ok, report


def failure_text(report, result):
    if report is None:
        return (result.get('stderr') or result.get('status') or 'no output')[-900:]
    unit = report.get('unit') or {}
    lines = [f'{f["test"]}: {f["detail"][-300:]}' for f in unit.get('failures', []) + unit.get('errors', [])]
    lines += [f'{s["check"]}: HTTP {s.get("status")}' for s in report.get('smoke', []) if not s.get('passed')]
    return '\n'.join(lines)[-900:]


def run_build(ws, slug, folder, idea, owners, *, runner, simulated=False):
    build = folder / 'build'
    plan_path = build / 'plan.json'
    plan = json.loads(plan_path.read_text()) if plan_path.exists() else build_plan(ws, slug, folder, idea, owners)
    build.mkdir(exist_ok=True)
    plan_path.write_bytes(_encode(plan))
    view = drive(ws, plan, simulated=simulated)
    results = {'workflow': plan['workflow_id'], 'workflow_state': view['state'], 'views': {'build': view},
               'security': [], 'checks': None, 'repair': None, 'seo': None}
    if view['state'] != 'proposal-only':
        results['status'] = 'generation-incomplete'
        return results
    files = files_of(ws, view)
    results['seo'] = seo_audit.audit(files['index.html'])
    results['security'] = security_review(files)
    if any(f['severity'] == 'high' for f in results['security']):
        results['status'] = 'security-blocked'
        return results
    app = build / 'app'
    assemble(app, files)
    first = runner(app, 'run_checks.py')
    ok, report = checks_passed(first)
    results['checks'] = {'first': {**first, 'report': report}}
    if first.get('status') == 'blocked':
        results['status'] = 'isolation-blocked'
        return results
    if not ok:
        repair_path = build / 'repair-plan.json'
        repair = (json.loads(repair_path.read_text()) if repair_path.exists() else
                  repair_plan(ws, slug, files['domain.py'], failure_text(report, first), owners['mvp-backend-fix']))
        repair_path.write_bytes(_encode(repair))
        fixed = drive(ws, repair, simulated=simulated)
        results['views']['repair'] = fixed
        results['repair'] = {'workflow': repair['workflow_id'], 'state': fixed['state']}
        if fixed['state'] == 'proposal-only':
            files['domain.py'] = files_of(ws, fixed)['domain.py']
            results['security'] = security_review(files)
            if any(f['severity'] == 'high' for f in results['security']):
                results['status'] = 'security-blocked'
                return results
            assemble(app, files)
            second = runner(app, 'run_checks.py')
            ok, report = checks_passed(second)
            results['checks']['after_repair'] = {**second, 'report': report}
    results['status'] = 'verified' if ok else 'tests-failed'
    return results
