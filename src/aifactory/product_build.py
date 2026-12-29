"""Approved build of an organisation's deliverables, whatever their type.

Same stages as the web MVP: plan (b-<slug>) -> file/v1 tasks on the existing runner -> static checks ->
isolated execution only for types with a runner -> at most one repair workflow (f-<slug>) -> results per
deliverable. A level is granted only by evidence of this run: `functionally-verified` means the tests of
that deliverable passed inside the verified isolation. Nothing is published, bought or deployed.
"""

import ast
import json
import os
from pathlib import Path
import re
import shutil

from . import assessment, company, consult, core, deliverables, local_workflow, mvp_build, organization, profiles, project_skills, projects, quality, settings, skill_acquisition, toolchains, venture
from .checkpoints import _encode, _unique
from .core import LocalFailure
from .reporting.validator import read_regular

_WORK = (900, 600, 400)  # bytes of approved claims per task dependency, paired with organization._BRIEFS
_PART, _PARTS = 2_400, 2
_LARGE = 21_000  # bytes per part of a file that only a larger worker can write; its artifact limit is 44,000
_MAX_PLAN = local_workflow.FULL_LIMIT + 10_000

# Generated tests share their process with the code they test, so that process reports nothing that is believed unless it
# carries a nonce it received on stdin before loading generated files. A fixed parent owns the report.
PYTHON_RUNNER = '''import json
from pathlib import Path
import secrets
import subprocess
import sys

here = Path(__file__).resolve().parent
report = {}
for path in sorted(here.glob('test_*.py')):
    nonce, row = secrets.token_hex(16), {'run': 0, 'passed': False, 'failures': []}
    try:
        done = subprocess.run([sys.executable, '-I', '-S', '-B', str(here / '_child_python.py'), path.stem], input=nonce,
                              capture_output=True, text=True, errors='replace', timeout=40)
        verdict = [line for line in done.stdout.splitlines() if line.startswith(nonce + ' ')]
        if done.returncode == 0 and len(verdict) == 1:
            _, run, passed, failures = verdict[0].split(' ', 3)
            row = {'run': int(run), 'passed': passed == '1', 'failures': json.loads(failures)}
        else:
            row['failures'] = [{'test': 'import', 'detail': (done.stderr or
                                f'the test process ended without a verdict (exit {done.returncode})')[-600:]}]
    except (subprocess.TimeoutExpired, ValueError) as error:
        row['failures'] = [{'test': 'import', 'detail': f'the test process gave no verdict: {type(error).__name__}'}]
    report[path.name] = row
print('\\n' + json.dumps({'tests': report}))
'''
PYTHON_CHILD = '''from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
import sys
import traceback
import unittest


def main():
    nonce, channel, write, dumps = sys.stdin.read().strip(), os.dup(1), os.write, json.dumps
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    noise, run, passed = io.StringIO(), 0, False
    try:
        with redirect_stdout(noise), redirect_stderr(noise):
            result = unittest.TextTestRunner(stream=noise).run(unittest.defaultTestLoader.loadTestsFromName(sys.argv[1]))
        run = result.testsRun - len(result.skipped) - len(result.expectedFailures)
        passed = run > 0 and result.wasSuccessful() and not result.skipped and not result.expectedFailures
        failures = [{'test': t.id(), 'detail': d[-600:]} for t, d in [*result.failures, *result.errors]][:10]
    except BaseException:
        failures = [{'test': 'import', 'detail': traceback.format_exc()[-600:]}]
    write(channel, f'\\n{nonce} {int(run)} {int(passed)} {dumps(failures)}\\n'.encode())
    os._exit(0)


main()
'''
NODE_PROBE = "console.log(JSON.stringify({ node: process.version }));\n"
NODE_RUNNER = '''// Fixed runner (Python-owned): parses page scripts and modules without running them, then runs each test file apart.
import { spawnSync } from 'node:child_process';
import { randomUUID } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';

const local = (name) => fileURLToPath(new URL(name, import.meta.url));
const first = (text, size) => String(text).split('\\n    at')[0].slice(0, size);
const manifest = JSON.parse(readFileSync(local('_manifest.json'), 'utf8'));
const report = { pages: {}, modules: {}, tests: {} };
for (const [page, scripts] of Object.entries(manifest.pages)) {
  report.pages[page] = [];
  for (const code of scripts) {
    try { new vm.Script(code, { filename: page }); }
    catch (error) { report.pages[page].push(first(error.stack ?? error, 600)); }
  }
}
for (const name of manifest.modules) {
  const done = spawnSync(process.execPath, ['--check', local(name)], { encoding: 'utf8', timeout: 20000 });
  report.modules[name] = done.status === 0 ? [] : [first(done.stderr || 'the syntax check did not finish', 600)];
}
for (const name of manifest.tests) {
  const nonce = randomUUID();
  const done = spawnSync(process.execPath, ['--disallow-code-generation-from-strings', '--frozen-intrinsics',
    '--max-old-space-size=256', local('_child_node.mjs'), name], { input: nonce, encoding: 'utf8', timeout: 40000 });
  const verdict = String(done.stdout).split('\\n').filter((line) => line.startsWith(nonce + ' '));
  const row = { run: 0, passed: false, failures: [] };
  if (done.status === 0 && verdict.length === 1) {
    const [, run, unproven, ...rest] = verdict[0].split(' ');
    row.run = Number(run);
    row.failures = JSON.parse(rest.join(' '));
    row.passed = row.run > 0 && unproven === '0' && row.failures.length === 0;
  } else {
    row.failures = [{ test: name, detail: first(done.stderr || 'the test process ended without a verdict', 600) }];
  }
  report.tests[name] = row;
}
console.log('\\n' + JSON.stringify(report));
'''
NODE_CHILD = '''import { readFileSync, writeSync } from 'node:fs';
import { run } from 'node:test';
import { fileURLToPath } from 'node:url';

const nonce = readFileSync(0, 'utf8').trim();
const file = fileURLToPath(new URL(process.argv[2], import.meta.url));
const stringify = JSON.stringify;
delete globalThis.process; // generated files find no runtime to reach
let passed = 0;
let unproven = 0;
const failures = [];
const stream = run({ files: [file], isolation: 'none', concurrency: false });
stream.on('test:pass', (event) => {
  if (event.details?.type === 'suite') return;
  if (event.skip === undefined && event.todo === undefined) passed += 1; else unproven += 1;
});
stream.on('test:fail', (event) => {
  const error = event.details?.error?.cause ?? event.details?.error;
  failures.push({ test: event.name, detail: String(error?.stack ?? error).split('\\n    at')[0].slice(0, 300) });
});
stream.on('end', () => writeSync(1, '\\n' + nonce + ' ' + passed + ' ' + unproven + ' ' + stringify(failures.slice(0, 10)) + '\\n'));
stream.resume();
'''


# --- plan ----------------------------------------------------------------------------------------------------

def _filler(size):
    """Expensive but realistic file content: quotes, line breaks and accents all grow when the prompt is JSON encoded."""
    row = '{"name": "Año", "size": 12.5},\n'
    return (row * (size // len(row.encode()) + 1)).encode()[:size].decode('utf-8', 'ignore')


def _claims(rows, size):
    text = ''
    for claim in rows:
        line = f'- {claim}\n'
        if len((text + line).encode()) > size:
            break
        text += line
    return text or organization._cut(f'- {rows[0]}', size)


def _namespace(path):
    """The constant under which Python embeds a tested module into a page."""
    return 'lib_' + re.sub(r'\W', '_', path.removesuffix('.mjs'))


def _task(org, workflow_id, task_id, row, harness, role, refs, method, person, dependencies, extra=()):
    kind = deliverables.TYPES[row['type']]
    return {'task_id': task_id, 'workflow_id': workflow_id, 'harness': harness, 'role': role, 'objective': row['objective'],
            'input_artifacts': [*refs, *([method] if method else [])], 'evidence_references': list(refs),
            'dependencies': list(dependencies),
            'constraints': ['Use only the supplied material; invent no facts, prices, services or test results.',
                            'No network, credentials, personal data or external URLs.', *extra,
                            *(organization.constraints(person, method) if method else [])],
            'output_schema': 'file/v1', 'acceptance_criteria': organization.criteria(org, row),
            'context_budget': venture._CONTEXT, 'output_budget': venture._OUTPUT if kind['max_bytes'] > 2_600 else 1_536,
            'repair_budget': 1, 'escalation_policy': 'persist-only', 'contract': {'path': row['path'], 'type': row['type']}}


def job(slug, builds=1):
    """Where the files of one venture are made and under which authority. A hiring trial has its own (talent.py)."""
    return {'workflow': f'b-{slug}' if builds == 1 else f'b-{slug}-r{builds}', 'repair': f'f-{slug}', 'authority': {'venture_approval': slug}}


def _together(org, row, paths):
    """What every author of one native project has to know: its files and the names that the tests will use."""
    kind = deliverables.TYPES[row['type']]
    group = kind.get('part_of') or (row['type'] if row['type'] == 'godot/project' else None)
    played = next((r for r in org['deliverables'] if r.get('play') and r['type'] == (group or row['type'])
                   and (group or r['id'] == row['id'])), None)
    lines = []
    if group:
        lines.append(organization._cut('Files of this project, all in res:// - ' + ', '.join(
            paths[r['id']] for r in org['deliverables'] if r['type'].startswith('godot/') or r['type'] in assessment._ASSETS), 330))
    if played:
        lines += toolchains.contract(played['type'], played['play'])
    started = toolchains.launch(org) if row['type'] in ('service/python-app', 'doc/markdown') else None
    return [*lines, started] if started else lines


def _attempt(state, org, data, work, texts, size, last, worker=None, where=None, former=None, legend=None):
    """(plan, problems). `worker` is the one whose prompt limit counts; None means the small local one."""
    where, people = where or job(state['slug'], state.get('builds', 1)), {p['id']: p for p in company.staff(data)}
    kinds = {row['id']: row['type'] for row in org['deliverables']}
    paths = {row['id']: row['path'] for row in org['deliverables']}
    makers = {eid: texts[eid] for eid in dict.fromkeys(row['employee'] for row in org['deliverables'])}
    artifacts, index, full = organization.methods(makers, size)
    room = _WORK[organization._BRIEFS.index(size)]
    named = {}
    for task_id in dict.fromkeys(dep for row in org['deliverables'] for dep in row['depends_on'] if dep not in kinds):
        key = named[task_id] = f'w{len(named) + 1}'
        named_sources = (legend or {}).get(task_id, '')
        artifacts[key] = venture._artifact(f'Approved draft {task_id}:\n{_claims(work[task_id], room - len(named_sources.encode()))}{named_sources}')
        full[key] = '\n'.join([f'Approved draft {task_id}:', *(f'- {claim}' for claim in work[task_id]), *([named_sources] if named_sources else [])])
    artifacts['idea'] = venture._artifact(f'Founder business idea: {state["idea"]}\nProduct: {org["product"]}')
    kept = {}
    for n, row in enumerate(org['deliverables'], 1):  # what was made before and what the evaluator did not accept in it
        if row['id'] in (former or {}):
            text, notes = former[row['id']]
            kept[row['id']] = f'p{n}'
            head = f'Your previous {row["path"]} was not accepted yet:\n{notes[:1_500] or "nothing is wrong in this file; keep it working with the others"}\nPrevious version:\n'
            artifacts[f'p{n}'] = venture._artifact(organization._cut(head + text, _PART))
            full[f'p{n}'] = head + text
    plan = {'version': 1, 'synthetic': True, 'workflow_id': where['workflow'], **where['authority'], 'artifacts': artifacts, 'tasks': []}
    if org.get('language'):
        plan['language'] = org['language']
    problems = []
    for row in org['deliverables']:
        person = people[row['employee']]
        harness, role = organization._role(data, person, 'file/v1', row['type'])
        files = [dep for dep in row['depends_on'] if dep in kinds]
        refs = ['idea', *(named[dep] for dep in row['depends_on'] if dep in named)]
        embedded = [f'Python embeds {paths[d]} before your scripts as the constant {_namespace(paths[d])}; call '
                    f'{_namespace(paths[d])}.<exported name> and do not copy its code.'
                    for d in files if row['type'] == 'web/html-app' and kinds[d] == 'code/js-module'][:2]
        embedded += [f'The page talks to {paths[d]} only through await api(method, path, data), which Python adds before your scripts: it returns '
                     '{status, body}, and api.account is the identified customer. Never call fetch; show body.error to the user.'
                     for d in files if row['type'] == 'web/html-app' and kinds[d] == 'service/python-app'][:1]
        again = ['Improve the previous version supplied as material: keep what works and solve everything that was not accepted.'] if row['id'] in kept else []
        if row['type'] in ('doc/markdown', 'data/csv') and any(dep in (legend or {}) for dep in row['depends_on']):
            embedded.append('Name a source by its recorded title, never by its address; cite no source that was not supplied.')
        task = _task(org, where['workflow'], row['id'], row, harness, role, [*refs, *([kept[row['id']]] if again else [])], index[row['employee']], person, files,
                     (*again, *embedded, *_together(org, row, paths)))
        limits = {dep: deliverables.ceiling(kinds[dep], worker or profiles.StrataWorker) for dep in files}
        supplied = {paths[dep]: _filler(limits[dep]) for dep in files}
        for budget in ((task['output_budget'], 1_536) if last else (task['output_budget'],)):
            task['output_budget'] = min(budget, task['output_budget'])
            try:
                local_workflow._file_context(task, plan, supplied, worker)
                break
            except LocalFailure:
                continue
        else:
            over = organization.excess(local_workflow._file_context(task, plan, supplied, organization._Unbounded()), task)
            costs = {**{paths[d]: len(_encode(supplied[paths[d]])) for d in files},
                     **{f'the drafts of {t}': len(_encode(artifacts[named[t]]['text'])) for t in row['depends_on'] if t in named}}
            top = max(costs, key=costs.get, default=None)
            sizes = ', '.join(f'{paths[d]} up to {limits[d]} bytes' for d in files) or 'no files'
            problems.append(f'deliverables "{row["id"]}": it does not fit the local worker context, {over} bytes too many, with '
                            f'{sizes} and {len(refs) - 1} drafts'
                            + (f' (the largest part is {top}, {costs[top]} bytes)' if top else '')
                            + '; depend on fewer or smaller types, or shorten the objective and acceptance')
        plan['tasks'].append(task)
    size_of_plan, limit = local_workflow.plan_size(plan), local_workflow.PLAN_LIMIT
    if size_of_plan > limit:
        problems.append(f'deliverables: the build plan has {size_of_plan} bytes, {size_of_plan - limit} over the limit of {limit}; '
                        'use fewer or shorter ones')
    return (plan if problems else organization.enrich(plan, full)), problems


def _sized(attempt, ws=None):
    """(plan, problems, local problems). What only a larger profile can build is planned for it; under the small one that
    task pauses with its reason. A new proposal (`ws` given) has to fit the active profile, so it is refused at once."""
    plan, problems = attempt(None)
    if problems and (ws is None or profiles.room(ws) >= local_workflow._RICH_PROMPT):
        larger = attempt(core.LargeWorker())
        if not larger[1]:
            return *larger, problems
    return plan, problems, problems


def _too_many(plan):
    """What the runner would refuse after the founder had approved: more conditions or criteria than one task may carry, or a longer one."""
    return [f'deliverables "{task["task_id"]}": it has {len(task[key])} {name} and one task carries {local_workflow.MAX_TEXTS} of up to {local_workflow.TEXT_BYTES} bytes; {fix}'
            for task in plan['tasks'] for key, name, fix in (
                ('constraints', 'conditions', 'depend on fewer modules, or prove fewer things in its steps'), ('acceptance_criteria', 'criteria', 'write fewer or shorter ones, or give a topic to another file'))
            if len(task[key]) > local_workflow.MAX_TEXTS or any(not local_workflow._text(text, local_workflow.TEXT_BYTES) for text in task[key])]


def fit(ws, state, org, data, texts):
    """(problems, budgets) of the future build plan, found before the organisation is stored. Claims are assumed to fill
    their whole room with accented letters, the most expensive text a prompt can carry."""
    claim = 'á' * (_WORK[0] // 2)
    work = {t['id']: [claim] * 6 for t in org['tasks']}
    plan, problems, small = _sized(lambda worker: organization._fitted(
        lambda size, last: _attempt(state, org, data, work, texts, size, last, worker)), ws)
    budgets = []
    for row, task in zip(org['deliverables'], plan['tasks']):
        kind = deliverables.TYPES[row['type']]
        wanted = venture._OUTPUT if kind['max_bytes'] > 2_600 else 1_536
        budgets.append({'deliverable': row['id'], 'output_tokens': task['output_budget'],
                        'local_file_bytes': deliverables.limit(row['type'], profiles.StrataWorker),
                        'claude_file_bytes': deliverables.limit(row['type'], core.LargeWorker),
                        'fits_local': not any(f'"{row["id"]}"' in problem for problem in small),
                        **({'warning': f'the local worker gets {task["output_budget"]} output tokens instead of {wanted}'}
                           if task['output_budget'] < wanted else {})})
    return [*problems, *_too_many(plan)], budgets


def _sources(ws, slug):
    try:
        return venture._read(venture._dir(ws, slug) / 'evidence.json')['sources']
    except (venture.VentureError, OSError, ValueError, KeyError):
        return []


def _named(ws, slug, items):
    """(claims with their citations, task -> the name and address of every source they cite): without them authors cite from memory."""
    sources = {s['id']: s for s in _sources(ws, slug)}
    work, legend = {}, {}
    for task, rows in items.items():
        cited = dict.fromkeys(i for row in rows for i in row.get('evidence_ids', ()) if i in sources)
        work[task] = [row['claim'] + (f' [{", ".join(own)}]' if (own := [i for i in row.get('evidence_ids', ()) if i in sources]) else '') for row in rows]
        if cited:
            legend[task] = 'Recorded sources: ' + '; '.join(f'{i} = "{sources[i]["title"]}", {sources[i]["url"]}' for i in cited) + '\n'
    return work, legend


def _approved_claims(ws, slug, org, simulated):
    """Claim rows of the exact drafts the founder approved, read from the verified workflow receipts."""
    folder = venture._dir(ws, slug)
    workflow = venture._read(folder / 'plan.json')['workflow_id']
    view = local_workflow.run_workflow(ws, {'action': 'status', 'workflow_id': workflow}, simulated=simulated)
    approved = venture._read(folder / 'deliverables.json')['proposals']
    if approved != {r['task_id']: r.get('proposal_sha256') for r in view['tasks']}:
        raise venture.VentureError('the drafts are not the ones the founder approved')
    return venture._items(ws, view)


def added_skills(ws, slug):
    """{(employee, skill, digest)} that a training of the founder's own build added after the approval, from the founder-side
    record only. They reach only the corrections that name them, so the approval and the build plan stay as they were."""
    record = venture.anchored(ws, slug)
    out = {tuple(row) for row in record.get('skills', ())}
    for employee, before in record.get('training', {}).items():  # stopped between a training and its note
        out |= {(eid, skill, sha) for eid, skill, sha in _held(ws, employee) if skill not in before['order']}
    return out


def settle_training(ws, slug):
    """After a training, or at the next build when one was interrupted: what was held before is put back as it was (Human Resources
    puts a skill first and may install other bytes of one that somebody holds), and only what is new is added, at the end."""
    training = venture.anchored(ws, slug).get('training')
    if not training or os.environ.get('FACTORY_SESSION'):
        return
    project = organization._project(ws)
    for employee, before in training.items():
        data = company.load_for(ws)
        for skill, (version, sha) in before['sha'].items():
            try:
                if venture._digest(read_regular(company._resolve(data['skills'][skill]['path'], ws.root), 1_000_000)) != sha:
                    skill_acquisition.rollback(project, skill)
                    restored = project_skills.load(project)
                    restored['skills'][skill]['version'] = version  # the approval names the version too
                    project_skills._commit(project, restored, f'the approved version of {skill}')
            except (OSError, ValueError, KeyError):
                continue  # it stays changed, and the approval says so
        data = project_skills.load(project)
        person = next((p for p in data['employees'] if p['id'] == employee), None)
        if person:
            order = [*(s for s in before['order'] if s in person['skills']), *(s for s in person['skills'] if s not in before['order'])]
            if order != person['skills']:
                person['skills'] = order
                project_skills._commit(project, data, f'the approved order of the skills of {employee}')
        added = [list(row) for row in _held(ws, employee) if row[1] not in before['order']]

        def note(record):
            record['skills'] = [*record.get('skills', ()), *(row for row in added if row not in record.get('skills', ()))]
            record.get('training', {}).pop(employee, None)
        venture.anchor(ws, slug, note)


def _held(ws, employee):
    """(employee, skill, digest of its bytes now) of everything that one employee has."""
    data = company.load_for(ws)
    out = []
    for person in data['employees']:
        for skill in person['skills'] if person['id'] == employee else ():
            try:
                raw = read_regular(company._resolve(data['skills'][skill]['path'], ws.root), 1_000_000)
            except (OSError, ValueError, KeyError):
                continue
            out.append((employee, skill, venture._digest(raw)))
    return out


def stored_version(ws, slug, org, stage, known):
    """(files, inspection) of one stored version, only when a build of the founder made that inspection (`known` holds its digest)
    and the files still reassemble to exactly what was inspected. Otherwise None."""
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,40}', stage):
        return None
    version, done = _stored(_folder(ws, slug, 'versions', stage, 'version.json')), _stored(_folder(ws, slug, f'{stage}.json'))
    if not version or not done or venture._digest(_encode(done)) not in known or not isinstance(version.get('raw'), dict):
        return None
    names = {row['id']: row['path'] for row in org['deliverables']}
    try:
        delivered = _assemble(org, version['raw'])[0]
        same = assessment.artifact_hash({names[i]: text for i, text in delivered.items()}) == done['artifact']
    except (KeyError, TypeError, AttributeError, ValueError):
        return None
    return (version['raw'], done) if same else None


def _without_added(ws, slug, data):
    added = added_skills(ws, slug)
    if added:
        out = {(eid, skill) for eid, skill, _ in added}
        data = {**data, 'employees': [{**p, 'skills': [s for s in p['skills'] if (p['id'], s) not in out]} for p in data['employees']]}
    return data


def check_fit(ws, slug):
    """Problems of the real build prompts, made from the accepted drafts, before the founder is asked to approve."""
    try:
        org = organization.load(ws, slug)
        if org is None:
            return []
        data, state, folder = _without_added(ws, slug, company.load_for(ws)), venture.load(ws, slug), venture._dir(ws, slug)
        workflow = venture._read(folder / 'plan.json')['workflow_id']
        simulated = not (ws.root / '.aifactory-runs/local-workflows/live' / workflow / 'checkpoint.json').exists()
        view = local_workflow.run_workflow(ws, {'action': 'status', 'workflow_id': workflow}, simulated=simulated)
        work, legend = _named(ws, slug, venture._items(ws, view))
        missing = sorted({t['id'] for t in org['tasks']} - set(work))
        if missing:
            return [f'there is no accepted draft for: {", ".join(missing)}']
        texts = organization.method_texts(ws, data, dict.fromkeys(row['employee'] for row in org['deliverables']))
        plan, problems = _sized(lambda worker: organization._fitted(
            lambda size, last: _attempt(state, org, data, work, texts, size, last, worker, legend=legend)))[:2]
        return [*problems, *_too_many(plan)]
    except (ValueError, OSError, KeyError) as error:  # VentureError, CompanyError and damaged receipts are problems too
        return [f'the build cannot be prepared: {error}']


def _folder(ws, slug, *parts):
    try:
        return projects.safe_path(ws.root, 'ventures', slug, 'build', *parts)  # refuses symlinks planted by a session
    except projects.ProjectError as error:
        raise venture.VentureError(str(error)) from None


def _stored(path):
    try:
        return json.loads(read_regular(path, _MAX_PLAN), object_pairs_hook=_unique)
    except FileNotFoundError:
        return None


def _build_plan(ws, slug, org, simulated, sourced=True, shared=True):
    """The one build plan of the approved drafts, organisation and verified skills. Stored plans are only compared."""
    data, state = _without_added(ws, slug, company.load_for(ws)), venture.load(ws, slug)
    texts = organization.method_texts(ws, data, dict.fromkeys(row['employee'] for row in org['deliverables']), shared=shared)
    items = _approved_claims(ws, slug, org, simulated)
    work, legend = _named(ws, slug, items) if sourced else ({task: [row['claim'] for row in rows] for task, rows in items.items()}, {})

    def attempt(worker):
        return organization._fitted(lambda size, last: _attempt(state, org, data, work, texts, size, last, worker, legend=legend))

    plan, problems, _ = _sized(attempt)
    if problems:
        raise organization.OrganizationError(problems)
    return plan


def prepare(ws, slug, *, simulated=False):
    """Create once, or read back, the approved build plan. Runs no model."""
    venture.require_build_approval(ws, slug, f'b-{slug}')
    org = organization.load(ws, slug)
    if org is None:
        raise venture.VentureError('this venture has no organisation; it uses the web MVP build')
    path = _folder(ws, slug, 'plan.json')
    stored = _stored(path)
    if stored is not None and _as_sent(ws, slug, org, stored, simulated):
        return stored
    plan = _build_plan(ws, slug, org, simulated)
    if stored is None:
        local_workflow._parse(ws, plan)
        venture._write(path, _encode(plan))
        digest = venture._digest(_encode(plan))
        venture.anchor(ws, slug, lambda record: record.setdefault('plans', []).append(digest))
        return plan
    raise venture.VentureError('the stored build plan does not match the approved organisation, drafts and skills; '
                               f'nothing was sent. Delete ventures/{slug}/build/plan.json to prepare it again')


def _as_sent(ws, slug, org, stored, simulated):
    """A stored plan is followed when a build of the founder wrote it, when everything in it was already answered (nothing of it
    is sent again) or when Python writes the same one, also the way earlier versions wrote it."""
    if venture._digest(_encode(stored)) in venture.anchored(ws, slug).get('plans', ()):
        return True
    workflow = stored.get('workflow_id') if isinstance(stored, dict) else None
    if workflow == job(slug, venture.load(ws, slug).get('builds', 1))['workflow'] and _sent_and_answered(ws, stored, simulated):
        return True
    for sourced, shared in ((True, True), (True, False), (False, True), (False, False)):  # claims without sources, skill texts whole
        try:
            if _encode(_build_plan(ws, slug, org, simulated, sourced, shared)) == _encode(stored):
                return True
        except ValueError:
            continue
    return False


def _sent_and_answered(ws, plan, simulated):
    """This very plan was sent and everything in it was answered: following it sends nothing."""
    workflow = plan.get('workflow_id') if isinstance(plan, dict) else None
    if not local_workflow._id(workflow) or not (venture.workflow_dir(ws, workflow, simulated) / 'checkpoint.json').exists():
        return False
    view = local_workflow.run_workflow(ws, {'action': 'status', 'workflow_id': workflow}, simulated=simulated)
    return view.get('plan_sha256') == venture._digest(_encode(plan)) and view['state'] == 'proposal-only'


def _drive(ws, plan, simulated):
    """A workflow that already exists under this id must be running exactly this plan before it is resumed."""
    workflow = plan['workflow_id']
    root = ws.root / '.aifactory-runs/local-workflows' / ('mock' if simulated else 'live') / workflow
    if (root / 'checkpoint.json').exists():
        view = local_workflow.run_workflow(ws, {'action': 'status', 'workflow_id': workflow}, simulated=simulated)
        if view.get('plan_sha256') != venture._digest(_encode(plan)):
            raise venture.VentureError(f'workflow {workflow} holds another plan than the approved one; it was not resumed')
    return mvp_build.drive(ws, plan, simulated=simulated)


# --- checks --------------------------------------------------------------------------------------------------

def _contents(ws, view, suffix=''):
    """task id -> text of every accepted file; name and type come from the organisation, not from the payload."""
    out = {}
    for row in view['tasks']:
        if row.get('state') == 'proposed':
            raw = read_regular(ws.root / row['artifact'], 128_000)
            if venture._digest(raw) != row['proposal_sha256']:
                raise venture.VentureError(f'{row["task_id"]} proposal digest mismatch')
            out[row['task_id'].removesuffix(suffix)] = json.loads(raw, object_pairs_hook=_unique)['content']
    return out


def _write_tree(folder, files):
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    for name, text in files.items():
        (folder / name).write_text(text)
        (folder / name).chmod(0o444)


def _report(result):
    """Last output line of a fixed runner, or None when it did not finish."""
    if result.get('status') != 'completed' or result.get('exit_code') != 0:
        return None
    try:
        value = json.loads(result['stdout'].strip().rpartition('\n')[2])
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def _execute(app, org, files, runner):
    """Run generated tests in isolation. Returns raw results per runtime with the parsed `report`."""
    rows = {row['id']: row for row in org['deliverables'] if row['id'] in files}
    tests = {kind: [r['path'] for r in rows.values() if deliverables.TYPES[r['type']]['runner'] == kind
                    and 'subject' in deliverables.TYPES[r['type']]] for kind in ('python', 'node')}
    pages = {r['path']: deliverables.inline_scripts(files[i]) for i, r in rows.items() if r['type'] == 'web/html-app'}
    modules = [r['path'] for r in rows.values() if r['path'].endswith('.mjs')]
    if not (tests['python'] or tests['node'] or pages or modules):
        return {}
    _write_tree(app, {**{r['path']: files[i] for i, r in rows.items()}, '_run_python.py': PYTHON_RUNNER,
                      '_child_python.py': PYTHON_CHILD, '_probe.mjs': NODE_PROBE, '_run_node.mjs': NODE_RUNNER,
                      '_child_node.mjs': NODE_CHILD,
                      '_manifest.json': json.dumps({'tests': tests['node'], 'pages': pages, 'modules': modules})})
    out = {}
    if tests['python']:
        done = runner(app, '_run_python.py')
        out['python'] = {**done, 'report': _report(done)}
    if tests['node'] or pages or modules:
        ready = runner(app, '_probe.mjs', runner='node')
        if ready.get('status') == 'completed' and _report(ready) is None:
            ready = {**ready, 'status': 'unavailable', 'reason': 'node-cannot-run-in-isolation'}
        if ready.get('status') == 'completed':
            ready = runner(app, '_run_node.mjs', runner='node')
        # A syntax check alone that cannot run is a limitation of the files, not a blocked build.
        out['node'] = {**ready, 'report': _report(ready), 'required': bool(tests['node'] or pages)}
    return out


def _exercises(test, path):
    """A passed test file proves a module only when it uses something it imports from that module."""
    if path.endswith('.py'):
        try:
            tree = ast.parse(test)
        except (SyntaxError, ValueError):
            return False
        stem = path.removesuffix('.py')
        bound = {(a.asname or a.name) for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))
                 for a in n.names if (n.module if isinstance(n, ast.ImportFrom) else a.name) == stem}
        return any(isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load) and n.id in bound
                   for c in tree.body if isinstance(c, ast.ClassDef) for n in ast.walk(c))
    found = re.findall(rf'import\s+([^;\'"]*?)\s+from\s*[\'"]\./{re.escape(path)}[\'"]', test)
    names = [n for clause in found for n in re.findall(r'[A-Za-z_$][\w$]*', re.sub(r'(?:[\w$]+|\*)\s+as\s+', '', clause))]
    rest = deliverables._js_code(deliverables._JS_IMPORT.sub('', test))  # a name in a title or a comment is not a use
    return any(re.search(rf'(?<![\w$.]){re.escape(n)}(?![\w$])', rest) for n in names)


def _assess(org, files, runs, opened=None):
    """Level and problems per deliverable, plus what a repair should change: id -> failure text."""
    by_id = {row['id']: row for row in org['deliverables']}
    texts = {by_id[i]['path']: text for i, text in files.items()}
    rows, repairs, passed = {}, {}, set()
    for i, row in by_id.items():
        out = rows[i] = {'state': 'generated' if i in files else 'not-generated', 'level': None, 'problems': [], 'evidence': []}
        if i not in files:
            continue
        out['problems'] = deliverables.check(row['type'], files[i], siblings=texts)
        out['level'] = 'generated' if out['problems'] else 'static-valid'
        if out['problems']:
            repairs[i] = '\n'.join(out['problems'])
    for i, row in by_id.items():  # parsed without running, so a broken module is found even without tests
        errors = ((runs.get('node') or {}).get('report') or {}).get('modules', {}).get(row['path'])
        if errors and i in files:
            rows[i].update(level='generated', problems=[*rows[i]['problems'], *(f'Syntax error: {e}' for e in errors)])
            repairs[i] = '\n'.join(rows[i]['problems'])
    for i, row in by_id.items():
        out, kind = rows[i], deliverables.TYPES[row['type']]
        run = runs.get(kind['runner']) or {}
        if out['level'] != 'static-valid' or not run or run['status'] in ('blocked', 'unavailable'):
            continue
        report = run['report'] or {}
        crash = (run.get('stderr') or f'the isolated run ended as {run["status"]}')[-600:]
        if row['type'] == 'web/html-app':
            errors = report.get('pages', {}).get(row['path'])
            if errors is None or errors:
                out.update(level='generated', problems=[f'Script error: {e}' for e in errors or [crash]])
                repairs[i] = '\n'.join(out['problems'])
            else:
                out['evidence'].append('inline scripts compiled in isolation')
        elif 'subject' in kind:
            if any(rows.get(d, {}).get('level') == 'generated' for d in row['depends_on']):
                out['problems'] = ['Not run: the file it tests has errors.']
                continue
            result = report.get('tests', {}).get(row['path'])
            if result and result['passed'] is True and result['run'] > 0:
                passed.add(i)
                out['level'] = 'functionally-verified'
                out['evidence'].append(f'{result["run"]} tests passed in isolation')
                continue
            failures = (result or {}).get('failures') or [{'test': row['path'], 'detail': crash}]
            out['problems'] = [f'Test failed: {f["test"]}: {f["detail"][-300:]}' for f in failures][:6]
            # A test file that cannot load is its own fault; a failed assertion is fixed in the module under test.
            broken = any('_FailedTest' in f['test'] or f['test'] == 'import' or f['test'].endswith(row['path']) for f in failures) and result
            subject = next(d for d in row['depends_on'] if by_id.get(d, {}).get('type') == kind['subject'])
            repairs.setdefault(i if broken else subject, '\n'.join(out['problems'])[-900:])
    for report in (opened or {}).values():
        if report['status'] != 'completed':
            continue
        adapter, tool = toolchains.get(report['tool']), f'{toolchains.get(report["tool"]).name} {report["version"] or ""}'.strip()
        for i, problems in assessment.culprits(org, files, report).items():
            broken = by_id[i]['path'] in report['errors']
            rows[i].update(level='generated' if broken else rows[i]['level'], problems=[*rows[i]['problems'], *problems])
            repairs[i] = '\n'.join(filter(None, [repairs.get(i), *problems]))[-900:]
        clean = not report['errors'] and all(step['passed'] for step in report['steps'])
        for i, row in by_id.items():
            if i not in files or row['type'] not in adapter.types or rows[i]['level'] != 'static-valid':
                continue
            own = [s for s in report['steps'] if s.get('file') in (None, row['path'])]
            if clean and own:
                rows[i].update(level='functionally-verified', evidence=[*rows[i]['evidence'], f'{len(own)} steps passed in {tool}'])
            elif not report['errors']:
                rows[i]['evidence'].append(f'opened in {tool} without errors' + ('' if own or not deliverables.TYPES[row['type']].get('played') else '; no steps were declared to prove its behaviour'))
    for i, row in by_id.items():
        if rows.get(i, {}).get('evidence') == ['inline scripts compiled in isolation']:
            rows[i]['evidence'].append('not executed in a browser')
        testers = [t for t in passed if i in by_id[t]['depends_on'] and _exercises(files[t], row['path'])]
        if rows[i]['level'] == 'static-valid' and deliverables.TYPES[row['type']]['level'] == 'functionally-verified' and testers:
            rows[i].update(level='functionally-verified', evidence=[f'verified by {", ".join(sorted(by_id[t]["path"] for t in testers))}'])
    return rows, {i: text for i, text in repairs.items() if i in files}


_BESIDE = 90_000  # bytes of the other files that one correction may read


_ASKED, _ASKED_SMALL = 6_000, 900  # characters of what one correction asks: a larger worker reads all of it


def _fair(text, size):
    """The same requests in less room: each line gives up its end, so that none disappears whole behind the ones before it."""
    lines = [line for line in text.split('\n') if line.strip()]
    if len(text) <= size or not lines:
        return text[:size]
    room, left, cut = size - len(lines), len(lines), {}
    for n in sorted(range(len(lines)), key=lambda n: len(lines[n])):  # what a short line does not use is for the long ones
        cut[n] = lines[n][:max(0, room // left)]
        room, left = room - len(cut[n]), left - 1
    return '\n'.join(cut[n] for n in range(len(lines)) if cut[n])


def _repair_plan(ws, state, org, files, repairs, where=None, workflow=None, beside=None, *, owners=None, methods=None, rewrite=()):
    """One bounded workflow with one task per broken file: the current file when it fits, else a rewrite. A larger worker also reads, `beside`
    it, the files that it depends on or that its problems name: without them a correction can contradict what it does not see. `beside` is
    True or False for a plan that was already sent, whatever the profile is now. `owners` gives a file to another employee, `methods`
    adds the text of their skills [brief, whole] and a file in `rewrite` is written again without reading the current one."""
    beside = profiles.room(ws) >= local_workflow._RICH_PROMPT if beside is None else beside
    where, data, by_id = where or job(state['slug'], state.get('builds', 1)), company.load_for(ws), {row['id']: row for row in org['deliverables']}
    people, paths = {p['id']: p for p in company.staff(data)}, {row['id']: row['path'] for row in org['deliverables']}
    plan = {'version': 1, 'synthetic': True, 'workflow_id': workflow or where['repair'], **where['authority'], 'tasks': [],
            'artifacts': {'idea': venture._artifact(f'Founder business idea: {state["idea"]}\nProduct: {org["product"]}')}}
    for n, (i, failure) in enumerate(repairs.items(), 1):
        row, person = by_id[i], people[(owners or {}).get(i, by_id[i]['employee'])]
        method = (methods or {}).get(i)
        harness, role = organization._role(data, person, 'file/v1', row['type'])
        subject = deliverables.TYPES[row['type']].get('subject')  # tests are rewritten against the module they import
        needed = [i, *(d for d in row['depends_on'] if subject and by_id.get(d, {}).get('type') == subject)]
        together = _together(org, row, paths)
        failure = re.sub(r'0x[0-9a-fA-F]+', '0x0', failure).strip()  # the plan must come out the same when rebuilt
        title = f'Problems found in the previous {row["path"]}:'
        failed = {f'x{n}': venture._artifact(f'{title}\n{_fair(failure, _ASKED_SMALL) or "unknown"}')}
        if beside and len(failure) > _ASKED_SMALL:
            failed[f'x{n}']['full'] = f'{title}\n{_fair(failure, _ASKED)}'
        current = {}
        for k, dep in enumerate(needed):
            if i in rewrite and dep == i:
                continue
            raw = files[dep].encode()
            if len(raw) > _PART * _PARTS:  # only a larger worker writes files like this one, and it reads them whole
                for part in range(0, len(raw), _LARGE):
                    title = f'Current {by_id[dep]["path"]}, part {part // _LARGE + 1}:'
                    text = raw[part:part + _LARGE].decode('utf-8', 'ignore')
                    current[f'c{n}-{k}-{part // _LARGE}'] = {**venture._artifact(f'{title}\n{organization._cut(text, _PART)}'),
                                                             'full': f'{title}\n{text}'}
                continue
            for part in range(0, len(raw), _PART):
                current[f'c{n}-{k}-{part // _PART}'] = venture._artifact(
                    f'Current {by_id[dep]["path"]}, part {part // _PART + 1}:\n{raw[part:part + _PART].decode("utf-8", "ignore")}')
        others, room = {}, _BESIDE
        named = [d for d in by_id if d not in needed and d in files and (d in row['depends_on'] or re.search(rf'(?<![\w.-]){re.escape(paths[d])}(?![\w-])', failure))]
        for dep in named if beside else ():
            size = len(files[dep].encode())
            if size <= min(room, 2 * _LARGE):
                title = f'{paths[dep]}, another file of the product as it is now, only so that yours agrees with it:'
                others[f'o{list(by_id).index(dep) + 1}'] = {**venture._artifact(f'{title}\n{organization._cut(files[dep], 300)}'), 'full': f'{title}\n{files[dep]}'}
                room -= size
        # What the next corrections need for their own file comes first: the other files only take the room that is left.
        later = [files[j].encode() for j in list(repairs)[n:]]
        slots = 16 - sum(1 + max(1, -(-len(raw) // (_LARGE if len(raw) > _PART * _PARTS else _PART))) for raw in later)
        weight = local_workflow.FULL_LIMIT - 20_000 - int(1.2 * sum(map(len, later)))
        if others and (len({**plan['artifacts'], **failed, **current, **others}) > slots
                       or len(_encode({**plan, 'artifacts': {**plan['artifacts'], **failed, **current, **others}})) > weight
                       or local_workflow.plan_size({**plan, 'artifacts': {**plan['artifacts'], **failed, **current, **others}}) > local_workflow.PLAN_LIMIT - 2_500 * (len(later) + 1)):
            others = {}
        rich = bool(others) or any('full' in blob for blob in (*current.values(), *failed.values()))
        fits = len(current) <= _PARTS * len(needed)
        for extra in ([{**current, **others}] if fits and others else []) + ([current] if fits else []) + [{}]:
            known = {f'm{n}': {**venture._artifact(organization._cut(method[0], organization._BRIEFS[0])), 'full': method[1]}} if method else {}
            artifacts = {**plan['artifacts'], **failed, **known, **extra}
            kept = any(key.startswith(f'c{n}-') for key in extra)
            task = _task(org, plan['workflow_id'], f'{i}-fix', row, harness, role, ['idea', *failed, *extra], next(iter(known), None), person, (),
                         [f'{("Correct the current file and keep what works" if rich else "Correct the current file") if kept else "Write the file again"} so that every listed problem is solved.',
                          *together])
            try:
                if len(artifacts) > 16 or len(_encode({**plan, 'artifacts': artifacts})) > local_workflow.FULL_LIMIT - 10_000:
                    continue
                local_workflow._file_context(task, {**plan, 'artifacts': artifacts}, {}, core.LargeWorker() if rich and extra else None)
            except LocalFailure:
                continue
            plan['artifacts'] = artifacts
            plan['tasks'].append(task)
            break
    if org.get('language'):
        plan['language'] = org['language']
    if not plan['tasks'] or local_workflow.plan_size(plan) > local_workflow.PLAN_LIMIT:
        return None
    organization.enrich(plan, {key: blob.pop('full') for key, blob in plan['artifacts'].items() if re.fullmatch(r'm\d+', key) and 'full' in blob})
    local_workflow._parse(ws, plan)
    return plan


_EXPORT = re.compile(r'^export[ \t]+(?=(?:async[ \t]+)?(?:function\b\*?|class\b|const\b|let\b)[ \t]*([A-Za-z_$][\w$]*))', re.M)
_EXPORT_LIST = re.compile(r'^export[ \t]*\{([^}]*)\}[ \t]*;?[ \t]*$', re.M)


def _classic(path, module):
    """A self-contained ES module as one classic script, or None when it cannot be rewritten safely."""
    names = _EXPORT.findall(module)
    body = _EXPORT.sub('', module)
    for clause in _EXPORT_LIST.findall(body):
        for part in filter(None, map(str.strip, clause.split(','))):
            old, _, new = part.partition(' as ')
            names.append(f'{new.strip()}: {old.strip()}' if new else old)
    body = _EXPORT_LIST.sub('', body)
    if not names or re.search(r'^\s*(?:import|export)\b', body, re.M) or '</script' in body.lower() or '<!--' in body:
        return None
    return f'const {_namespace(path)} = (() => {{\n{body}\nreturn {{ {", ".join(names)} }};\n}})();'


def _assemble(org, files):
    """(delivered texts, embedded modules per page). Python puts the security policy and the very module the tests ran
    into each page, so the page needs no copy of its own."""
    by_id = {row['id']: row for row in org['deliverables']}
    out, embedded = dict(files), {}
    for i, row in by_id.items():
        if row['type'] != 'web/html-app' or i not in files:
            continue
        served = any(by_id.get(dep, {}).get('type') == 'service/python-app' for dep in row['depends_on'])
        page, scripts = deliverables.seal(files[i], served), [f'<script>\n{toolchains.CLIENT}\n</script>'] if served else []
        for dep in row['depends_on']:
            path = by_id.get(dep, {}).get('path')
            if by_id.get(dep, {}).get('type') != 'code/js-module' or dep not in files:
                continue
            script = None if deliverables.check('code/js-module', files[dep]) else _classic(path, files[dep])
            entry = {'path': path, 'embedded': script is not None, 'sha256': venture._digest(files[dep].encode()),
                     'called': any(f'{_namespace(path)}.' in s for s in deliverables.inline_scripts(files[i]))}
            embedded.setdefault(i, []).append(entry)
            if script:
                scripts.append(f'<script>\n{script}\n</script>')
        start = page.index('">', page.index('<meta charset')) + 2 if scripts else 0
        out[i] = page[:start] + ''.join(scripts) + page[start:] if scripts else page
    return out, embedded


def _embedding(entries, rows, org):
    """What can honestly be said about the modules a page depends on."""
    ids = {row['path']: row['id'] for row in org['deliverables']}
    notes = []
    for entry in entries:
        tested = rows[ids[entry['path']]]['level'] == 'functionally-verified'
        if not entry['embedded']:
            notes.append(f'{entry["path"]} could not be embedded: any copy in the page is unverified')
        elif not entry['called']:
            notes.append(f'{entry["path"]} is embedded but the page does not call it: the page runs its own unverified code')
        else:
            notes.append(f'{entry["path"]} is embedded as tested' if tested else f'{entry["path"]} is embedded but not tested')
    return notes


def _status(view, rows, runs, verdict=None):
    if view['state'] in ('pending', 'paused'):
        return 'generation-paused'
    if any(row['level'] is None for row in rows.values()):
        return 'generation-incomplete'
    if any(row['level'] == 'generated' for row in rows.values()):
        return 'checks-failed'
    if any(row['problems'] for row in rows.values()):
        return 'tests-failed'
    if any(run['status'] == 'blocked' and run.get('required', True) for run in runs.values()):
        return 'isolation-blocked'
    if verdict and verdict['status'] == 'revise':
        return 'quality-rejected'
    if verdict and verdict['status'] == 'below-target':
        return 'below-target'
    return 'verified' if all(row['level'] == 'functionally-verified' for row in rows.values()) else 'static-valid'


def run(ws, slug, *, runner, simulated=False, examine=None, judge=None, coach=None):
    """Generate (or resume), check, open, evaluate and repair once. Safe to call again."""
    if judge is None and not simulated and not venture.bound_requirements(ws, slug):
        # Approved without requirements: written now, by a build of the founder, and said to be later than the approval.
        try:
            needed = quality.derive(ws, slug, force=True)
            venture.anchor(ws, slug, lambda record: record.update(requirements=needed, after_approval=True))
        except (consult.ConsultError, venture.VentureError, OSError):
            pass
    plan = prepare(ws, slug, simulated=simulated)
    org = organization.load(ws, slug)
    state = venture.load(ws, slug)
    return {**produce(ws, state, org, plan, lambda *parts: _folder(ws, slug, *parts), job(slug, state.get('builds', 1)), runner=runner,
                      simulated=simulated, examine=examine, judge=judge, coach=coach),
            'tool_gaps': organization.tool_gaps(org), 'organization_sha256': organization.digest(org)}


def _methods(ws, org):
    """skill id -> the text its authors received, for the evaluator's check that a method was really applied."""
    data, out = company.load_for(ws), {}
    for text in (whole for _, whole in organization.method_texts(ws, data, dict.fromkeys(r['employee'] for r in org['deliverables'])).values()):
        for block in re.split(r'(?=^Method reference from skill )', text, flags=re.M):
            found = re.match(r'Method reference from skill (\S+) ', block)
            if found:
                out[found[1]] = block.split('\n', 1)[-1]
    return out


def _spent(view=None, verdict=None, decision=None):
    """Tokens and model seconds that the receipts of one inspection recorded; what was not recorded is left out."""
    rows = [(row.get('prompt_tokens'), row.get('completion_tokens'), row.get('latency_seconds'), bool(row.get('models')))
            for row in (venture._usage(view)['per_task'] if view else ())]
    rows += [(r['tokens']['input'], r['tokens']['output'], r['seconds'], bool(r['receipt'])) for r in (verdict or {}).get('reviews', ()) if 'tokens' in r]
    asked = ((decision or {}).get('acted') or {}).get('tokens') or (decision or {}).get('tokens') or {}
    rows += [(asked.get('input'), asked.get('output'), None, True)] if asked else []
    known = [row for row in rows if row[3]]
    out = {}
    if any(row[0] or row[1] for row in known):
        out['tokens'] = {'input': sum(row[0] or 0 for row in known), 'output': sum(row[1] or 0 for row in known)}
    if any(row[2] for row in known):
        out['seconds'] = round(sum(row[2] or 0 for row in known), 3)
    return out


def _passed(done):
    return sum(bool(step['passed']) for report in (*done['opened'].values(), *_tested(done['runs']).values()) for step in report.get('steps', ()))


_RUNGS = ('correct', 'correct again', 'train', 'tool', 'verify', 'takeover', 'rewrite', 'founder request')
_OPENING = {'correct': '', 'correct again': 'This was asked before and is still open. ', 'train': 'Apply the method you were given to this. ', 'tool': 'The choice of tool was reviewed and stays. ',
            'verify': 'A measured step now checks this, so make it pass. ',
            'rewrite': 'The previous correction did not solve this, so write the file again from the start, agreeing with the other files. ',
            'takeover': 'You take this file over from a colleague who could not solve this: correct the current file and keep what works. ', 'founder request': 'The founder asked for one more correction. '}
_CAUSE_RUNG = {'skill-gap': 'train', 'tool-limit': 'tool', 'missing-verification': 'verify'}
_WIDENS = ('train', 'tool', 'takeover')  # they change what the founder approved, so only a build of their own takes them
_NEEDS_FOUNDER = 'the next strategy needs you: build or improve from your own terminal'


def _so_far(decisions):
    """(file -> employee who has it now, file -> added steps) after these iterations."""
    owners, steps = {}, {}
    for decision in decisions:
        acted = decision.get('acted') or {}
        owners.update(acted.get('owners', {}))
        for key, rows in acted.get('steps', {}).items():
            steps[key] = [*steps.get(key, []), *rows]
        steps.update(acted.get('steps_instead', {}))  # tried on the files, some were wrong and were written again
    return owners, steps


def _tried(decisions, done):
    """How many of these iterations had their added steps in this inspection: the steps of the later ones never met these files."""
    said = re.search(r' steps:(\w+)', done.get('checked_by') or '')
    for k in range(len(decisions), -1, -1):
        steps = _so_far(decisions[:k])[1]
        if (venture._digest(_encode(steps)) if steps else None) == (said and said[1]):
            return k
    return len(decisions)


def _seen(row, done):
    """What the last look at one file showed, for who writes or corrects its steps."""
    adapter = toolchains.for_type(row['type'])
    report = ({**done['opened'], **_tested(done['runs'])}.get(adapter.id) if adapter else None) or {}
    return [*report.get('observed', ()), *(f'{s["id"]}: {"passed" if s.get("passed") else "failed"}: {s.get("detail", "")}' for s in report.get('steps', ()))]


def _mended(base, before, steps, checked, needs, coach):
    """file -> its added steps, when some of the new ones fail on files that nobody changed: either the product breaks what is asked
    or the step expected something else, and who wrote them says which after seeing what happened. Steps that were already judged and
    the ones of the approved plan stay as they are."""
    out, look = {}, {'runs': checked[0], 'opened': checked[1]}
    for row in base['deliverables']:
        old, rows = before.get(row['id'], []), steps.get(row['id'], [])
        new = rows[len(old):]
        seen = _seen(row, look)
        if new and any(line.startswith(f'{s["id"]}: failed') for s in new for line in seen):
            again = coach.mend(base, {**row, 'play': [*row.get('play', []), *old]}, new, needs, seen)
            if again and again != new:
                out[row['id']] = [*old, *again]
    return out


def _augmented(org, steps):
    if not steps:
        return org
    return {**org, 'deliverables': [{**row, 'play': [*row.get('play', []), *steps[row['id']]]} if row['id'] in steps else row for row in org['deliverables']]}


def _choose_rungs(org, rows, causes, decisions, founder, may_widen, wrong, untried=()):
    """(deficiency with its cause and the strategy to try now) for those that still have an untried one, and whether one waits for
    the founder. A request is never sent twice; a file is written from scratch only at the end and only when it is in `wrong`."""
    kinds = {row['id']: row['type'] for row in org['deliverables']}
    out, waiting = [], False
    for row in rows:
        if row.get('requirement') and row['requirement'] in untried:  # its steps exist and these files were never looked at with them
            out.append({**row, 'cause': 'missing-verification', 'who': causes[row['key']]['employee'], 'why': '', 'strategy': 'verify'})
            continue
        before = [c for d in decisions for c in (*d.get('earlier', ()), *d.get('causes', ())) if c['key'] == row['key']]
        tried, cause = [c['strategy'] for c in before], causes[row['key']]
        ladder = ['correct', 'correct again', _CAUSE_RUNG.get(cause['cause']), 'takeover', 'rewrite' if row['file'] in wrong else None]
        if ladder[2] == 'verify':  # what lacks a proof needs a step, not another version of the file
            ladder[2:3] = []
            if row.get('requirement') and any(kind in toolchains.PLAYED for kind in kinds.values()) or kinds[row['file']] in toolchains.PLAYED:
                ladder.insert(0, 'verify')
        rung = next((r for r in ladder if r and r not in tried), None)
        if before and row.get('score', 0) > before[-1].get('score', 9) and row['request'] not in [c.get('request') for c in before]:
            rung = tried[-1]  # it moved forward: the same strategy, with what the reviewer asks now
        if rung is None and tried.count('founder request') < founder:
            rung = 'founder request'
        if rung in _WIDENS and not may_widen:
            rung, waiting = None, True
        if rung:
            asked_before = [c['request'] for c in before if c.get('request')]
            out.append({**row, 'cause': cause['cause'], 'who': cause['employee'], 'why': cause.get('why', ''), 'strategy': rung,
                        **({'before': asked_before[-1][:160]} if rung == 'correct again' and asked_before else {})})
    return out, waiting


def _colleague(ws, org, kind, taken):
    """Another member of this team who can produce that type of file."""
    data = company.load_for(ws)
    people = {p['id']: p for p in company.staff(data)}
    return next((eid for eid in organization.team(org) if eid not in taken and eid in people and organization._role(data, people[eid], 'file/v1', kind)), None)


def _act(ws, slug, org, decision, owners, problems, coach, passing, done=None):
    """Do what was decided before writing: training, tools, more steps, another employee. Returns what the correction needs."""
    rows = {row['id']: row for row in org['deliverables']}
    people = {p['id']: p for p in company.staff(company.load_for(ws))}
    acted = {'requests': {}, 'owners': {}, 'methods': {}, 'rewrite': [], 'steps': {}, 'skills_added': [], 'employee_changes': [], 'tool_changes': [],
             'checks_added': [], 'tokens': decision.get('tokens') or {}}
    once = {}  # one training per employee and one colleague per file in an iteration, however many things are open
    for item in decision['causes']:
        file, rung, row = item['file'], item['strategy'], rows[item['file']]
        owner = acted['owners'].get(file) or owners.get(file) or row['employee']
        new = owner
        if rung == 'train' and coach:
            data = company.load_for(ws)
            person = {p['id']: p for p in company.staff(data)}.get(item['who'])
            new = item['who'] if person and person.get('model') == 'worker' and organization._role(data, person, 'file/v1', row['type']) else owner
            if ('train', new) not in once:
                order = [skill for _, skill, _ in _held(ws, new)]
                entries = company.load_for(ws)['skills']
                sha = {skill: [entries[skill]['version'], digest] for eid in {new, *organization.team(org)} for _, skill, digest in _held(ws, eid)}
                venture.anchor(ws, slug, lambda record: record.setdefault('training', {}).setdefault(new, {'order': order, 'sha': sha}))
                need = item['text']
                if item['key'].startswith('dimension:'):  # a score is not a competency that can be searched for
                    need = f'{quality.DIMENSIONS[item["key"].partition(":")[2]]["what"]} in {row["type"]} files'
                once['train', new] = coach.train(new, need)
                settle_training(ws, slug)
                before = decision['held'].get(new, order)  # also when an earlier try was interrupted after the training
                acted['skills_added'] += [{'employee': new, 'skill': skill} for _, skill, _ in _held(ws, new) if skill not in before]
        elif rung == 'tool' and coach:
            change = coach.tool(row)
            if change not in acted['tool_changes']:
                acted['tool_changes'].append(change)
        elif rung == 'verify' and item.get('requirement') and item['requirement'] in decision.get('untried', ()):
            item['proof'] = True
            continue
        elif (rung == 'verify' or rung == 'founder request' and item['cause'] == 'missing-verification') and coach:
            # A document cannot be played: what it promises is proven in the page or the service, the first one that can show it.
            for played in sorted((r for r in rows.values() if r['type'] in toolchains.PLAYED), key=lambda r: (r['id'] != file, r['type'] == 'service/python-app')):
                if played['id'] != file and not item.get('requirement'):
                    continue
                have = [*played.get('play', []), *acted['steps'].get(played['id'], [])]
                added = coach.steps(org, {**played, 'play': have, **({'seen': _seen(played, done)} if done else {})}, item['text'])
                known = {s['id'] for s in have}
                added = [s for s in added if s['id'] not in known]
                if added and not toolchains.play_problems(played['type'], [*have, *added], toolchains.MAX_PLAYED):
                    acted['steps'][played['id']] = [*acted['steps'].get(played['id'], []), *added]
                    acted['checks_added'].append({'file': played['path'], 'requirement': item.get('requirement'), 'steps': [s['id'] for s in added], 'by': quality.EMPLOYEES['functional-qa']})
                    item['proof'] = True
                    break
            if item.get('proof'):
                continue  # only the proof was missing: the file stays as it is until the new steps say otherwise
        elif rung == 'takeover':
            if ('takeover', file) not in once:
                once['takeover', file] = _colleague(ws, org, row['type'], {owner, row['employee']}) or (coach and coach.specialist(row, item['text']))
            new, owner = once['takeover', file], row['employee'] if file not in owners else owners[file]
            if not new and file in decision.get('wrong', ()):  # a broken file that nobody else can take is written again
                rung = item['strategy'] = 'rewrite'
                new = owner
            if not new and decision.get('founder'):  # the founder asked: the call is not spent on a rung that nobody can take
                rung = item['strategy'] = 'founder request'
                new = owner
            if not new:
                item['failed'] = 'nobody else can take this file over'
                continue
        if new != owner and acted['owners'].get(file) != new:
            acted['owners'][file] = new
            acted['employee_changes'].append({'from': owner, 'to': new, 'why': item['text']})
        if rung in ('train', 'takeover'):
            data = company.load_for(ws)
            fresh = {s['skill'] for s in acted['skills_added'] if s['employee'] == new}  # the new one first: a small worker reads only the start
            data = {**data, 'employees': [{**p, 'skills': sorted(p['skills'], key=lambda s: s not in fresh)} for p in data['employees']]}
            try:
                acted['methods'][file] = list(organization.method_texts(ws, data, [new])[new])
            except (venture.VentureError, KeyError):
                pass
        if rung == 'rewrite':
            acted['rewrite'].append(file)
        opening = f'The founder asked for one more correction, number {decision.get("founder")}. ' if rung == 'founder request' else _OPENING[rung]
        if item.get('before'):
            opening += f'The earlier request was: {item["before"]} The reviewers now say: '
        acted['requests'].setdefault(file, []).append(opening + item['request'])
    asked = [item for item in decision['causes'] if not item.get('proof') and not item.get('failed')]
    if any(item.get('proof') for item in decision['causes']) and all(item['cause'] == 'missing-verification' for item in asked):
        for item in asked:  # nothing is known to be wrong: the new proofs are looked at before a file that may be right is written again
            item['failed'] = 'no step could show it yet'
        acted['requests'] = {}
    def wishes(file):  # they travel only with a file that is corrected anyway, after what is obliged; what passes now is said first
        requests = acted['requests'][file]
        requests.extend(w for w in problems.get(file, ()) if not any(w in said for said in requests))
    for file in acted['requests']:
        wishes(file)
    # A document that the requests name would describe the earlier version: it is corrected with them, and so is one that its own wishes name.
    # Only the original texts are searched, so the order of the plan changes nothing and no request is copied twice.
    original = {file: list(texts) for file, texts in acted['requests'].items()}
    documents = {i: re.compile(rf'(?<![\w./-]){re.escape(row["path"])}(?![\w-]|\.\w)') for i, row in rows.items()
                 if row['type'].startswith('doc/') and i not in original}
    pending, added = list(original), []
    for file in pending:  # it grows with every document that is added
        for i, named in documents.items():
            said = [text for text in original[file] if i != file and named.search(text)]
            if said and i not in original:
                original[i] = list(problems.get(i, ()))
                pending.append(i); added.append(i)
            for text in said:
                acted['requests'].setdefault(i, []).append(
                    f'{rows[file]["path"]} is corrected at the same time with this request; change here only what it makes untrue: {text}')
    for i in added:
        wishes(i)
    for file, requests in acted['requests'].items():
        still = [row['path'] for i, row in rows.items() if i not in acted['requests']]
        if still:
            requests.append(f'Only {rows[file]["path"]} changes now and {", ".join(still)} stays as it is: keep the texts, names and figures that it repeats, '
                            'whatever is asked here, so that they still agree.')
        if passing.get(file):
            requests.insert(0, organization._cut('Keep what passes now: ' + '; '.join(passing[file]), 250))
    return acted


def _phase(open_rows, wishes):
    """What one iteration works on. While anything obligatory is open, only that. Afterwards the lowest dimensions first and no
    more files than the setting. Returns (deficiencies, file -> wishes to add to a file that is written anyway)."""
    obliged = [r for r in open_rows if not r['key'].startswith(('dimension:', 'suggestion:'))]
    wishes = {file: list(rows) for file, rows in wishes.items()}
    if obliged:
        for row in open_rows:
            if row not in obliged:
                wishes.setdefault(row['file'], []).append(row['request'])
        return obliged, wishes
    chosen = list(dict.fromkeys(r['file'] for r in sorted(open_rows, key=lambda r: r.get('score', 9))))[:settings.QUALITY_FILES]
    return [r for r in open_rows if r['file'] in chosen], wishes


def _wrong(org, done):
    """Files that may be written from scratch: broken ones and the ones that a reviewer calls wrong in their structure."""
    ids = {row['path']: row['id'] for row in org['deliverables']}
    named = {ids[path] for path in (done['verdict'] or {}).get('structural', ()) if path in ids}
    return named | {i for i, row in done['rows'].items() if row['problems'] or row['level'] == 'generated'}


def _mark(problem):
    step = re.match(r'step "([^"]+)" failed', problem)
    return f'step:{step[1]}' if step else problem


def _newly_broken(before, rows):
    """file -> the errors it has now and did not have: a step or test that passed and fails, or a new error."""
    out = {}
    for i, row in rows.items():
        had = {_mark(p) for p in before.get(i, {}).get('problems', ())}
        new = [p for p in row['problems'] if _mark(p) not in had]
        if new:
            out[i] = new
    return out


def _good_steps(done):
    return {step['id'] for report in (*done['opened'].values(), *_tested(done['runs']).values()) for step in report.get('steps', ()) if step.get('passed')}


def _passing(org, done):
    """file -> what passes now for it: its requirements, its played steps and the tests of it."""
    verdict, passed, out = done['verdict'] or {}, _good_steps(done), {}
    for row in org['deliverables']:
        said = [r['text'] for r in verdict.get('requirements', ()) if r['verdict'] == 'met' and r['file'] == row['path']]
        said += [f'step {s["id"]}' for s in row.get('play', ()) if isinstance(s, dict) and s.get('id') in passed]
        said += [f'tests {t["path"]}' for t in org['deliverables'] if t['path'] in passed and row['id'] in t['depends_on']]
        out[row['id']] = said
    return out


def _lost(before, after):
    """What passed before and does not pass after: steps, tests and requirements."""
    now = {r['id']: r['verdict'] for r in (after['verdict'] or {}).get('requirements', ())}
    return sorted(_good_steps(before) - _good_steps(after)) + [r['text'] for r in (before['verdict'] or {}).get('requirements', ())
                                                             if r['verdict'] == 'met' and now and now.get(r['id']) != 'met']


def _round(stage, done, corrected=()):
    """One line of the history of a build: what was corrected and how it was judged afterwards."""
    verdict = done['verdict'] or {}
    failed = [f'{i}: {p}'[:200] for i, row in done['rows'].items() for p in row['problems']]
    return {'stage': stage, 'corrected': list(corrected), 'verdict': verdict.get('status'), 'scores': {k: v['score'] for k, v in (verdict.get('scores') or {}).items()},
            **({'level1': verdict['level1']} if 'level1' in verdict else {}), 'pending_dimensions': verdict.get('pending_dimensions') or {},
            'failed': failed + [f'{c["file"]}: {c["text"]}'[:200] for c in verdict.get('criteria', ()) if c['verdict'] == 'fail']
            + [f'{r["file"]}: {r["text"]}'[:200] for r in verdict.get('requirements', ()) if r['verdict'] == 'not-met']}


def _tested(runs):
    """The unit tests that ran in isolation, told to the evaluator like the steps of any other tool."""
    rows = [{'id': path, 'passed': bool(result['passed'] and result['run']), 'detail': f'{result["run"]} tests ran in isolation' + ('' if result['passed'] else f', {len(result.get("failures") or ())} failed')}
            for run in runs.values() for path, result in (((run or {}).get('report') or {}).get('tests') or {}).items()]
    return {'unit-tests': toolchains._report('completed', version=None, steps=rows)} if rows else {}


def _checks_version():
    """Digest of what opens and plays the files. A stored inspection made by other checks is made again."""
    probes = settings.DATA / 'tools' / 'probes'
    return venture._digest(b''.join(p.read_bytes() for p in sorted(probes.iterdir()) if p.is_file()) + Path(toolchains.__file__).read_bytes())


def _judged(ws, state, org, before):
    """The organisation as the judge needs it: also the sentence, the obligatory requirements, the sources and what passed before."""
    try:
        needed = venture.bound_requirements(ws, state['slug'])
    except (venture.VentureError, OSError, ValueError):
        needed = None
    out = {**org, 'idea': state.get('idea', ''), 'sources': _sources(ws, state['slug']), **({'obligatory': needed} if needed else {})}
    if before:
        reports = {**before['opened'], **_tested(before['runs'])}
        out['previous'] = {'steps': [s['id'] for r in reports.values() for s in r.get('steps', ()) if s.get('passed')],
                           'met': [r['id'] for r in (before['verdict'] or {}).get('requirements', ()) if r['verdict'] == 'met']}
        out['settled'] = before['verdict']
    return out


def _stage(number):
    """(name of the inspection after one correction, name of its plan). The first correction is automatic; the founder asks for the others."""
    return ('after-repair', 'repair-plan') if number == 1 else (f'after-round-{number}', f'repair-plan-{number}')


def produce(ws, state, org, plan, folder, where, *, runner, simulated=False, examine=None, judge=None, coach=None):
    """The files of one approved plan: checks, isolated tests, the real tool of each type, the independent evaluator and one
    correction of errors. A venture that is judged is then improved by itself, up to `[quality] iterations` times plus the ones the founder
    asks for (`rounds`), with another strategy whenever something stays open; the best inspected version is the one delivered. A hiring
    trial gets one correction of what was rejected. Only the files with problems are written again. Simulated runs open, judge and ask
    for help only with the functions they are given."""
    examine = examine or (None if simulated else toolchains.examine)
    judge = judge or (None if simulated else quality.judge)
    view = _drive(ws, plan, simulated)
    views, repair = {'build': view}, None
    files = _contents(ws, view)
    complete = view['state'] == 'proposal-only'
    names = {row['id']: row['path'] for row in org['deliverables']}
    rounds, checked_by = state.get('rounds', 1), f'{_checks_version()} opened:{bool(examine)} judged:{bool(judge)}'
    improving = judge is not None and 'venture_approval' in where['authority']
    coach = coach or (quality.Coach(ws) if improving and not simulated and judge is quality.judge else None)  # an injected judge brings its own
    limit = state.get('allowed', settings.QUALITY_ITERATIONS + rounds - 1)
    base = org  # the plan the founder approved; the steps that are added live in the iteration records
    slug = state.get('slug')
    venture_run = 'venture_approval' in where['authority']
    # Only a build of the founder can write beside the approval; what it notes there is all that a later build believes.
    founder = venture_run and venture.anchor(ws, slug, lambda record: record.setdefault('inspections', []))

    def note(key, value):
        def add(record):
            if value not in record.setdefault(key, []):
                record[key].append(value)
        venture.anchor(ws, slug, add)

    def known(key, value):
        return venture._digest(_encode(value)) in venture.anchored(ws, slug).get(key, ())

    def keep(stage, done):
        """Every inspected version with its files, so that any of them can be delivered again."""
        if (_stored(folder('versions', stage, 'version.json')) or {}).get('raw') != files:
            delivered = _assemble(base, files)[0]
            _write_tree(folder('versions', stage, 'files'), {names[i]: text for i, text in delivered.items()})
            venture._write(folder('versions', stage, 'version.json'), _encode({'stage': stage, 'inspection': f'{stage}.json', 'raw': files}))

    def check_only(stage, org):
        """The deterministic checks of the current files, before anybody judges them."""
        delivered = _assemble(org, files)[0]
        runs = _execute(folder('app'), org, delivered, runner)
        opened = assessment.open_files(org, files, delivered, folder('pictures', stage), examine=examine) if examine else {}
        rows, repairs = _assess(org, files, runs, opened)
        return runs, opened, rows, repairs

    def inspect(stage, corrected, before=None, org=org, added=None, only_known=False, after=None, checked=None):
        check = checked_by + (f' steps:{venture._digest(_encode(added))}' if added else '')
        """Checks of the current files, stored: tools measure slightly different values every time, and a correction must be
        asked for exactly once. They are made again when the checks themselves changed, unless a correction already followed."""
        delivered = _assemble(org, files)[0]
        artifact = assessment.artifact_hash({names[i]: text for i, text in delivered.items()})
        path = folder(f'{stage}.json')
        saved = _stored(path)
        # A build of the founder starts nothing from an inspection that a session wrote: only a correction that was already
        # sent is followed, as it has to be reproduced. Otherwise the files are opened and judged again.
        foreign = founder and saved and not known('inspections', saved) and not (venture.workflow_dir(ws, after or where['repair'], simulated) / 'checkpoint.json').exists()
        if (saved and not foreign and saved.get('artifact') == artifact and not (saved['verdict'] or {}).get('reason')
                and (corrected.exists() or saved.get('checked_by') == check) and (not only_known or known('inspections', saved))):
            return saved
        earlier = stage == 'first-pass' and corrected.exists() and not path.exists()  # repaired before tools were used
        if checked:
            runs, opened, rows, repairs = checked[0], checked[1], checked[2], dict(checked[3])
        else:
            runs = _execute(folder('app'), org, delivered, runner)
            opened = assessment.open_files(org, files, delivered, folder('pictures', stage), examine=examine) if examine and not earlier else {}
            rows, repairs = _assess(org, files, runs, opened)
        verdict = None
        if judge and not earlier and not any(row['level'] in (None, 'generated') for row in rows.values()):  # broken files are repaired first
            seen = _judged(ws, state, org, before) if 'venture_approval' in where['authority'] else org  # a hiring trial has no level 1
            verdict = judge(ws, seen, files, delivered, {**opened, **_tested(runs)}, methods=_methods(ws, org),
                            subject=where['workflow'])
        for i, wishes in quality.fixes(org, verdict or {}).items():
            repairs[i] = '\n'.join(filter(None, [repairs.get(i), *wishes]))[:_ASKED]
        done = {'artifact': artifact, 'checked_by': check, 'runs': runs, 'opened': opened, 'rows': rows, 'repairs': repairs, 'verdict': verdict}
        # Whatever could not run yet (no isolation, no tool, no login) is tried again next time.
        if not earlier and all(r['status'] in ('completed', 'timeout', 'skipped') for r in (*runs.values(), *opened.values())):
            venture._write(path, _encode(done))
        if founder:
            note('inspections', venture._digest(_encode(done)))
        return done
    if complete:
        now = first = inspect('first-pass', folder('repair-plan.json'))
    else:
        rows, repairs = _assess(org, files, {})
        now = first = {'runs': {}, 'opened': {}, 'rows': rows, 'repairs': repairs, 'verdict': None}
    checks, seen_at, history = {'first': first['runs']}, 'first-pass', []
    if complete:
        history.append({**_round('first-pass', first), 'strategy': 'first build', 'causes': [], 'kept': True, 'regressions': [], 'repaired': [],
                        **_spent(view, first['verdict'])})
        keep('first-pass', first)
    best = (seen_at, now, dict(files))
    number, errors_first, iterations, stopped, decisions, reverted = 0, 0, 0, None, [], None
    unwritten = []
    while complete:
        stage, name = _stage(number + 1)
        workflow = venture.repair_workflow(where['repair'], number + 1)
        # Broken files are corrected before anybody looks at them, and that does not use up the corrections of what the evaluator rejects.
        free = now['verdict'] is None and not errors_first and not iterations
        decision, acted = None, {}
        if improving and not (free and judge and any(row['problems'] for row in now['rows'].values())):
            verdict_now = now['verdict'] or {}
            suggested = quality.suggestions(base, now) if state.get('polish') and iterations < limit else []
            if verdict_now.get('status') == 'sample-passed' and not suggested and not any(row['problems'] for row in now['rows'].values()):
                stopped = 'it was accepted'
                break
            record = folder(f'iteration-{number + 1}.json')
            decision = _stored(record)
            if decision and not known('records', decision):
                decision = None  # not written by a build of the founder: decided and worked out again, never believed
            may_widen = founder and not folder(f'{name}.json').exists()  # a plan that was sent is followed as it was made
            open_rows, wishes = _phase(quality.deficiencies(_augmented(base, _so_far(decisions)[1]), now) or suggested, quality.extras(now['verdict'], base))
            if not decision or (decision.get('stop') and (decision['limit'], decision.get('founder')) != (limit, rounds - 1)):
                why = ('improvement is turned off' if not limit else 'the maximum number of iterations was reached' if iterations >= limit else
                       'the review could not be completed' if verdict_now.get('reason') else
                       'nothing a correction can resolve' if not open_rows else None)
                if why:
                    stopped = why  # said, not stored: it is decided again when something changes
                    break
                people = {p['id']: p for p in company.staff(company.load_for(ws))}
                team = {eid: people[eid]['title'] for eid in organization.team(base) if eid in people}
                if coach:
                    causes, spent = coach.classify(org, open_rows, team, where['workflow'])
                else:
                    causes, spent = {r['key']: {'cause': 'author-error', 'employee': r['employee']} for r in open_rows}, {}
                earlier = [*decision.get('earlier', ()), *decision.get('causes', ())] if decision else []
                wrong = _wrong(base, now)
                untried = {c['requirement'] for d in decisions[_tried(decisions, now):] for c in (d.get('acted') or {}).get('checks_added', ()) if c.get('requirement')}
                chosen, waiting = _choose_rungs(base, open_rows, causes, [*decisions, {'causes': earlier}], rounds - 1, may_widen, wrong, untried)
                if waiting and not chosen:
                    stopped = _NEEDS_FOUNDER  # not stored: a build of the founder decides it
                    break
                held = {p['id']: p['skills'] for p in company.load_for(ws)['employees'] if p['id'] in team}
                decision = {'number': number + 1, 'base': seen_at, 'limit': limit, 'causes': chosen, 'tokens': spent, 'held': held, 'earlier': earlier,
                            'founder': rounds - 1, 'wrong': sorted(wrong), **({'untried': sorted(untried)} if untried else {}),
                            **({'waiting_for_founder': True} if waiting else {}), **({} if chosen else {'stop': 'no untried strategy is left'})}
                venture._write(record, _encode(decision))  # decided before anything is done about it
                note('records', venture._digest(_encode(decision)))
            if decision.get('stop'):
                stopped = decision['stop']
                break
            if 'acted' not in decision:
                decision['acted'] = _act(ws, slug, base, decision, _so_far(decisions)[0], wishes, coach,
                                         _passing(_augmented(base, _so_far(decisions)[1]), now), now)
                venture._write(record, _encode(decision))
                note('records', venture._digest(_encode(decision)))
            acted = decision['acted']
            decisions.append(decision)
            if not acted['requests'] and (acted['steps'] or any(c.get('proof') for c in decision['causes'])):  # the same files, looked at again with the new steps: nothing is written
                iterations += 1
                number += 1
                steps, checked = _so_far(decisions)[1], None
                if coach and 'mended' not in acted and not folder(f'{stage}.json').exists():  # a proof is tried before anybody pays to judge it
                    checked = check_only(stage, _augmented(base, steps))
                    needs = [r['text'] for r in (now['verdict'] or {}).get('requirements', ()) if r['verdict'] != 'met']
                    again = _mended(base, _so_far(decisions[:_tried(decisions, now)])[1], steps, checked, needs, coach)
                    acted['mended'] = sorted(again)
                    if again:
                        acted['steps_instead'], checked = again, None
                        steps = _so_far(decisions)[1]
                    venture._write(record, _encode(decision))
                    note('records', venture._digest(_encode(decision)))
                org = _augmented(base, steps)
                done = inspect(stage, folder(f'{_stage(number + 1)[1]}.json'), now, org, steps, after=venture.repair_workflow(where['repair'], number + 1), checked=checked)
                checks[stage.replace('-', '_')] = done['runs']
                history.append({**_round(stage, done, []), 'strategy': 'verify', 'kept': True, 'regressions': _lost(best[1], done), 'repaired': [],
                                'causes': [{'deficiency': c['text'], 'cause': c['cause'], 'employee': c['who'], 'action': c['strategy']} for c in decision['causes']],
                                **_spent(verdict=done['verdict'], decision=decision)})
                keep(stage, done)
                best, now, seen_at = (stage, done, dict(files)), done, stage  # it knows more about the same product
                continue
            if not acted['requests']:
                stopped = 'no untried strategy is left'
                venture._write(record, _encode({**decision, 'stop': stopped}))
                note('records', venture._digest(_encode({**decision, 'stop': stopped})))
                break
            iterations += 1
            asked = {i: '\n'.join(filter(None, [*now['rows'][i]['problems'], *wishes]))[:_ASKED] for i, wishes in acted['requests'].items() if i in files}
        else:
            if number >= rounds + errors_first or (improving and errors_first):
                break
            errors_first = errors_first or int(judge is not None and now['verdict'] is None)
            asked = now['repairs']
        number += 1
        owners, steps = _so_far(decisions)
        org = _augmented(base, steps)
        path = folder(f'{name}.json')
        stored = _stored(path)
        # The order of the files is part of the plan, and a record read back may have another one: follow the plan that was sent.
        sent = [t['task_id'].removesuffix('-fix') for t in stored['tasks']] if stored else [row['id'] for row in org['deliverables']]
        asked = {i: asked[i] for i in sorted(asked, key=lambda i: (sent.index(i) if i in sent else len(sent), i))}
        # A plan that was sent says by itself whether it showed the other files: neither the version nor the profile of now decides it.
        beside = any(re.fullmatch(r'o\d+', key) for key in stored['artifacts']) if stored else None
        if stored:  # a plan that was sent corrected the files that fitted in it: the others wait for the next one
            asked = {i: text for i, text in asked.items() if i in sent} or asked
        fix, wanted = None, dict(asked)
        while asked and fix is None:
            fix = _repair_plan(ws, state, org, files, asked, where, workflow, beside=beside, owners=owners, methods=acted.get('methods'),
                               rewrite=acted.get('rewrite', ()))
            if fix is None and (stored or len(asked) == 1):
                break
            if fix is None:  # too much for one plan: the last files wait, and what stays open is asked again in the next iteration
                asked.popitem()
        asked = asked if fix else wanted
        if stored is None and fix:
            venture._write(path, _encode(fix))
            if founder:
                note('plans', venture._digest(_encode(fix)))
        elif stored is not None and (fix is None or _encode(stored) != _encode(fix)):
            # Another version of the program may word the same plan in another way: one that this program wrote, or that was already
            # answered, is followed as it was sent. Nothing else is run or read.
            if known('plans', stored) or _sent_and_answered(ws, stored, simulated):
                fix = stored
            elif founder and decision:  # given up without counting it: the founder's build asks for its own correction instead
                decisions.pop()
                iterations -= 1
                continue
            else:
                fix, repair = None, {'workflow': workflow, 'state': 'not-reproduced', 'deliverables': []}
        written = {t['task_id'].removesuffix('-fix') for t in (fix or {}).get('tasks', ())}
        why = ('the plan that was sent for it cannot be made again' if stored else 'its correction does not fit what one plan can carry')
        for i in (asked if fix else wanted):  # what only waits for the next plan is not listed
            if i not in written and (row := {'file': names[i], 'why': why}) not in unwritten:
                unwritten.append(row)
        if fix is None:
            stopped = 'a correction could not be made' if asked else stopped
            break
        views['repair' if number == 1 else f'repair-{number}'] = fixed = _drive(ws, fix, simulated)
        repair = {'workflow': fix['workflow_id'], 'state': fixed['state'],
                  'deliverables': [t['task_id'].removesuffix('-fix') for t in fix['tasks']]}
        changed = _contents(ws, fixed, '-fix')
        claimed = (venture._stopped(fixed) or {}).get('state') == 'claimed'
        if changed:
            files.update(changed)
            touched = [row['id'] for row in org['deliverables'] if row['id'] in changed]  # only what really changed
            next_plan, after = folder(f'{_stage(number + 1)[1]}.json'), venture.repair_workflow(where['repair'], number + 1)
            checked, repaired = None, []
            if improving and decision:  # what the correction broke is repaired once, before anybody judges it
                error_path, error_flow = folder(f'{name}-errors.json'), venture.repair_workflow(where['repair'], 1000 + number)
                mend = _stored(error_path)
                if mend and not (known('plans', mend) or _sent_and_answered(ws, mend, simulated)):
                    mend = None
                if not mend and not folder(f'{stage}.json').exists():
                    checked = check_only(stage, org)
                    broken = _newly_broken(best[1]['rows'], checked[2])
                    if broken:
                        mend = _repair_plan(ws, state, org, files, {i: 'Your correction broke this. Fix exactly these errors and keep the rest: ' + ' '.join(rows)[:700]
                                                                    for i, rows in broken.items() if i in files}, where, error_flow, owners=owners)
                        if mend:
                            venture._write(error_path, _encode(mend))
                            note('plans', venture._digest(_encode(mend)))
                if mend:
                    views[f'repair-errors-{number}'] = mended = _drive(ws, mend, simulated)
                    more = _contents(ws, mended, '-fix')
                    files.update(more)
                    repaired = [names[i] for i in names if i in more]
                    checked = None if more else checked
                    if mended['state'] in ('pending', 'paused'):
                        view, stopped = mended, 'waiting for a correction to be written'
                        break
            done = inspect(stage, next_plan, now, org, steps, after=after, checked=checked)
            strategy = max((c['strategy'] for c in decision['causes'] if not c.get('failed')), key=_RUNGS.index) if decision else 'fix errors'
            causes_said = [{'deficiency': c['text'], 'cause': c['cause'], 'employee': c['who'], 'action': c.get('failed') or c['strategy']}
                           for c in (decision or {}).get('causes', ())]

            def recorded(label, done, corrected, causes, spent, repaired):
                kept = not improving or quality.standing(done, _passed(done)) >= quality.standing(best[1], _passed(best[1]))
                checks[label.replace('-', '_')] = done['runs']
                history.append({**_round(label, done, corrected), 'strategy': strategy, 'causes': causes, 'kept': kept,
                                'regressions': _lost(best[1], done), 'repaired': repaired, **spent})
                keep(label, done)
                return kept
            if recorded(stage, done, touched, causes_said, _spent(fixed, done['verdict'], decision), repaired):
                best, now, seen_at = (stage, done, dict(files)), done, stage
            else:  # a worse version is not built on: the next correction starts from the best one again
                reverted, files = stage, dict(best[2])
                worse = _newly_broken(best[1]['rows'], done['rows'])
                good = [i for i in touched if i not in worse]
                if decision and worse and good:  # keep the files whose own checks did not get worse, if together they pass them
                    corrected_files = _contents(ws, fixed, '-fix')
                    files.update({i: corrected_files[i] for i in good})
                    mixed = check_only(f'{stage}-mixed', org)
                    if not _newly_broken(best[1]['rows'], mixed[2]):
                        done = inspect(f'{stage}-mixed', next_plan, now, org, steps, after=after, checked=mixed)
                        if recorded(f'{stage}-mixed', done, good, [], _spent(verdict=done['verdict']), []):
                            best, now, seen_at = (f'{stage}-mixed', done, dict(files)), done, f'{stage}-mixed'
                    files = dict(best[2])
        if fixed['state'] in ('pending', 'paused'):
            view, stopped = fixed, 'waiting for a correction to be written'
            break
        if claimed and number >= rounds:
            stopped = 'a correction could not be made'
            break  # nobody knows whether it was corrected: only a round that the founder asked for may ask again
    seen_at, now, files = best[0], best[1], best[2]
    org = _augmented(base, _so_far(decisions)[1])
    chosen = venture.anchored(ws, slug).get('chosen') if venture_run else None
    if chosen and chosen['rounds'] == rounds:  # the founder went back to a version of their choice
        found = stored_version(ws, slug, base, chosen['stage'], venture.anchored(ws, slug).get('inspections', ()))
        if found:
            seen_at, files, now = chosen['stage'], found[0], found[1]
    best_stage, sure = seen_at, venture_run and complete and known('inspections', now)
    if complete and founder and judge and not sure and now['verdict'] is not None:
        # A session made this inspection: before it counts, the delivered files are opened and judged again by this build.
        added = _so_far(decisions)[1]
        now = inspect('confirm', folder('never.json'), None, org, added, only_known=True)
        seen_at, sure = 'confirm', known('inspections', now)
    runs, rows, opened, verdict = now['runs'], now['rows'], now['opened'], now['verdict']
    delivered, embedded = _assemble(org, files)
    owners = _so_far(decisions)[0]
    _write_tree(folder('product'), {names[i]: text for i, text in delivered.items()})
    for report in opened.values():  # native results of the tool (a solid, a program) travel with their sources
        for made in report['artifacts']:
            source = folder('pictures', seen_at, report['tool'], made['file'])
            if source.is_file() and source.stat().st_size < 64_000_000:
                shutil.copyfile(source, folder('product') / made['file'])
    services = [row for row in org['deliverables'] if row['type'] == 'service/python-app' and row['id'] in files]
    if services and 'venture_approval' in where['authority']:  # the same server that was tested, so that the founder can use it
        shutil.copyfile(settings.DATA / 'tools' / 'probes' / 'service_host.py', folder('product') / 'serve.py')
        for n, row in enumerate(services):
            (folder('product') / ('checks.json' if n == 0 else f'checks-{n + 1}.json')).write_text(json.dumps(row.get('play', []), indent=1, ensure_ascii=False) + '\n')
    states = {r['task_id']: r['state'] for r in views['build']['tasks']}
    judged = {}
    for item in (verdict or {}).get('criteria', ()):
        judged.setdefault(item['file'], []).append({k: item[k] for k in ('text', 'verdict', 'proof')})
    listed = []
    for row in org['deliverables']:
        out, limits = rows[row['id']], [deliverables.available(row['type'])[1]]
        kind = deliverables.TYPES[row['type']]
        ran = runs.get(kind['runner']) or {}
        if ran.get('status') in ('blocked', 'unavailable'):
            limits.append(f'not executed: {ran.get("reason", ran["status"])}')
        adapter = toolchains.for_type(row['type'])
        report = opened.get(adapter.id) if adapter else None
        if report and report['status'] != 'completed':
            limits.append(f'not opened in {adapter.name}: {report["reason"]}')
        proven = out['level'] == 'functionally-verified'
        limits = [] if proven else limits
        if row['type'] == 'web/html-app' and row['id'] in files:
            limits.append('the security policy blocks network requests, not navigation to another page')
        if row['type'].startswith(('code/', 'godot/script')) and row['id'] in files:
            limits.append('the static policy is not a sandbox: review the code before running it elsewhere')
        if row['type'] == 'service/python-app' and row['id'] in files:
            page = next((names[r['id']] for r in org['deliverables'] if r['type'] == 'web/html-app' and row['id'] in r['depends_on']), None)
            limits.append(f'to use it: python3 serve.py {row["path"]}{" " + page if page else ""} --demo; it has no real sign-in, so it only listens on this machine')
        notes = _embedding(embedded.get(row['id'], ()), rows, org)
        own = judged.get(row['path'], [])
        unjudged = [a for a in organization.criteria(org, row) if a not in {j['text'] for j in own if j['verdict'] != 'no-evidence'}]
        limits += [*notes, *(['acceptance criteria are not checked automatically'] if unjudged and not own else [])]
        listed.append({'id': row['id'], 'path': row['path'], 'type': row['type'], 'employee': owners.get(row['id'], row['employee']), **out,
                       'skills_read': _skills_read(ws, state, plan, row),
                       'state': out['state'] if row['id'] in files else states.get(row['id'], 'pending'),
                       'sha256': venture._digest(delivered[row['id']].encode()) if row['id'] in files else None,
                       'limitation': '; '.join(filter(None, limits)), 'acceptance_not_checked': unjudged, 'acceptance_judged': own,
                       'embedded': embedded.get(row['id'], []),
                       'needs_professional_review': org['professional_review']})
    game = next((row['id'] for row in org['deliverables'] if row['type'] == 'godot/project'), None)
    native = (_native(org, delivered, folder) if game and rows[game]['level'] == 'functionally-verified' and 'venture_approval' in where['authority']
              and examine is toolchains.examine else [])
    seen = {tool: {k: r[k] for k in ('version', 'status', 'reason', 'errors', 'steps', 'notes', 'artifacts')} | {'pictures': [
        str(Path(p).relative_to(ws.root)) for p in r['pictures']]} for tool, r in opened.items()}
    return {'kind': 'organization', 'workflow': plan['workflow_id'], 'workflow_state': views['build']['state'],
            'status': _status(view, rows, runs, verdict), 'artifact': assessment.artifact_hash({names[i]: text for i, text in delivered.items()}), 'views': views, 'repair': repair, 'checks': checks, 'deliverables': listed,
            'opened': seen, 'native': native, 'rounds': history, 'quality': _quality(ws, verdict), 'quality_before': _quality(ws, first['verdict']) if now is not first else None,
            **({'anchored': sure} if venture_run else {}),
            **({'improvement': _improvement(org, history, decisions, first, now, best_stage, reverted, iterations, limit, stopped, chosen, unwritten)} if improving and complete else {}),
            'problems_before': {names[i]: r['problems'] for i, r in first['rows'].items() if r['problems']} if now is not first else {},
            'security': [{'file': d['path'], 'severity': 'high', 'finding': p} for d in listed if d['level'] == 'generated' for p in d['problems']]}


def _improvement(org, history, decisions, first, last, best, reverted, iterations, limit, stopped, chosen, unwritten):
    """The record of the loop: where it started and ended, what it fixed and changed, what it cost and why it ended."""
    def figures(done):
        verdict = done['verdict'] or {}
        return {'level1': verdict.get('level1'), 'scores': {k: v['score'] for k, v in (verdict.get('scores') or {}).items()}}
    was, left = ([row['text'] for row in quality.deficiencies(org, done)] for done in (first, last))
    acted = [d.get('acted') or {} for d in decisions]
    out = {'iterations': iterations, 'max': limit, 'best': best, 'reverted_from': reverted, 'initial': figures(first), 'final': figures(last),
           'fixed': [text for text in was if text not in left], 'open': left, 'stopped': stopped, 'not_written': unwritten,
           **{key: [row for a in acted for row in a.get(key, ())] for key in ('skills_added', 'employee_changes', 'tool_changes', 'checks_added')},
           **({'reverts': chosen['log']} if chosen else {})}
    tokens = [row['tokens'] for row in history if 'tokens' in row]
    seconds = [row['seconds'] for row in history if 'seconds' in row]
    if tokens:
        out['tokens'] = {key: sum(row[key] for row in tokens) for key in ('input', 'output')}
    if seconds:
        out['seconds'] = round(sum(seconds), 3)
    return out


def _skills_read(ws, state, plan, row):
    """The skills of the author whose text was inside what the worker of the build task read; the small one reads only the start."""
    task = next((t for t in plan['tasks'] if t['task_id'] == row['id']), None)
    blob = next((plan['artifacts'][k] for k in (task or {}).get('input_artifacts', ()) if re.fullmatch(r'm\d+', k)), None)
    if blob is None:
        return []
    try:
        data = _without_added(ws, state.get('slug'), company.load_for(ws))
        whole = organization.method_texts(ws, data, [row['employee']])[row['employee']][1]
        rich = (profiles.worker(ws, role=deliverables.role(row)).prompt_limit or 0) >= local_workflow._RICH_PROMPT
        return organization.read_by(organization.skill_versions(data, row['employee']), blob.get('full', blob['text']) if rich else blob['text'], whole)
    except (ValueError, OSError, KeyError):
        return []


def _native(org, files, folder, targets=('windows', 'linux')):
    """The installable program of a verified game, made with the official templates. The Windows one is never started here."""
    adapter, out = toolchains.get('godot'), []
    names = {row['id']: row['path'] for row in org['deliverables'] if row['type'] in (*adapter.types, *assessment._ASSETS)}
    if toolchains.folder('godot-templates') is None:
        return [{'target': t, 'status': 'unavailable', 'reason': 'the official export templates are not installed: ./factory hr tool install godot-templates'} for t in targets]
    target_folder = folder('native')
    if target_folder.exists():
        shutil.rmtree(target_folder)
    target_folder.mkdir(parents=True)
    for target in targets:
        report = adapter.export({names[i]: files[i] for i in names if i in files}, target, target_folder)
        out.append({'target': target, 'status': report['status'], 'reason': report['reason'], **(report['artifacts'][0] if report['artifacts'] else {})})
    return out


def _quality(ws, verdict):
    if verdict is None:
        return None
    return {**verdict, 'pictures': [str(Path(p).relative_to(ws.root)) for p in verdict.get('pictures', ())]}
