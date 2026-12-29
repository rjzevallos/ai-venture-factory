"""Approved MVP build with mocked Swift and a test-only unisolated runner over fixed fictional fixtures.

These tests never execute model output: every file below is a hand-written fixture. Real isolation
is covered by tests/test_isolation_live.py, which runs only when the Bubblewrap probe passes.
"""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from aifactory import local_workflow, mvp_build, seo_audit, venture
from aifactory.adapters.strata import StrataAdapter, StrataResult
from aifactory.authorization import authorize
from aifactory.broker import isolation, sandbox_run
from aifactory.broker.isolation import ProbeResult

from tests.test_venture import IDEA, SOURCES, reply as draft_reply

SPEC = {'title': 'Fictional parts finder', 'functions': [
    {'name': 'find_parts', 'params': [{'name': 'model', 'type': 'str'}], 'returns': 'list', 'requirement': 'R1',
     'description': 'Parts compatible with a bike model.', 'example': {'model': 'City E1'}},
    {'name': 'count_parts', 'params': [{'name': 'category', 'type': 'str'}], 'returns': 'int', 'requirement': 'R2',
     'description': 'Number of parts in a category.', 'example': {'category': 'battery'}}],
    'sample_data': [{'part': 'Battery 36V', 'model': 'City E1', 'category': 'battery'},
                    {'part': 'Brake pads', 'model': 'City E1', 'category': 'brakes'},
                    {'part': 'Battery 48V', 'model': 'Urban X2', 'category': 'battery'}]}
DOMAIN = '''def find_parts(records, model):
    if not isinstance(model, str) or not model.strip():
        return []
    key = model.strip().lower()
    return [r for r in records if r["model"].lower() == key]


def count_parts(records, category):
    return sum(1 for r in records if r["category"] == category)
'''
BROKEN = DOMAIN.replace('if r["model"].lower() == key]', ']')
TESTS = '''import unittest

import domain
from spec import SPEC

RECORDS = SPEC["sample_data"]


class DomainTests(unittest.TestCase):
    def test_find_parts_r1(self):
        self.assertEqual([r["part"] for r in domain.find_parts(RECORDS, "City E1")], ["Battery 36V", "Brake pads"])

    def test_find_parts_empty_model_r1(self):
        self.assertEqual(domain.find_parts(RECORDS, ""), [])

    def test_count_parts_r2(self):
        self.assertEqual(domain.count_parts(RECORDS, "battery"), 2)
'''
PAGE = '''<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>Buscador ficticio de recambios para e-bikes</title>
<meta name="description" content="Encuentra recambios compatibles con tu bicicleta electrica por modelo.">
</head><body><h1>Recambios compatibles</h1>
<form id="f"><label>Modelo <input id="m"></label><button>Buscar</button></form><pre id="out"></pre>
<script>
document.getElementById("f").addEventListener("submit", async (e) => {
  e.preventDefault();
  const r = await fetch("/api/find_parts", {method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({model: document.getElementById("m").value})});
  document.getElementById("out").textContent = JSON.stringify(await r.json());
});
</script></body></html>'''


def fence(text, lang=''):
    return f'```{lang}\n{text}\n```'


def file_reply(domain_versions):
    versions = iter(domain_versions)

    def reply(self, ws, prompt, budget):
        match = re.search(r'"file":"([a-z_.]+)"', prompt)
        if not match:
            return draft_reply(self, ws, prompt, budget)
        name = match.group(1)
        body = {'api_spec.json': lambda: json.dumps(SPEC), 'domain.py': lambda: fence(next(versions), 'python'),
                'index.html': lambda: fence(PAGE, 'html'), 'test_domain.py': lambda: fence(TESTS, 'python')}[name]()
        return StrataResult('proposed', body, 300, metrics={'prompt_tokens': 1000, 'completion_tokens': 300,
                                                            'latency_seconds': 10.0, 'finish_reason': 'stop'})
    return reply


def unisolated(app, script):
    """Test-only stand-in for sandbox_run.run over the fixed fixtures above."""
    done = subprocess.run([sys.executable, '-I', '-S', '-B', str(Path(app) / script)], capture_output=True,
                          timeout=60, text=True, check=False)
    return {'status': 'completed', 'exit_code': done.returncode, 'isolation': 'test-unisolated',
            'stdout': done.stdout, 'stderr': done.stderr}


OBSERVED = lambda: ProbeResult('observed', 'offline-probe-passed')


class MvpBuildTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(); self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.ws = authorize(self.root, self.root, scope='prototype', origin='direct', synthetic=True)
        guard = patch('aifactory.adapters.strata._SHARED_ROOT', self.root / 'shared')
        guard.start(); self.addCleanup(guard.stop)
        engram = patch.object(venture, '_remember', return_value='saved'); engram.start(); self.addCleanup(engram.stop)

    def approved(self, chat, domains):
        chat.side_effect = file_reply(domains)
        slug = venture.create(self.ws, IDEA)['slug']
        venture.add_evidence(self.ws, slug, SOURCES)
        venture.run(self.ws, slug, simulated=True)
        out = venture.collect(self.ws, slug, simulated=True)
        venture.approve(self.ws, slug, f'APPROVE MVP {slug} {out["deliverables_sha256"][:12]}')
        return slug

    @patch.object(StrataAdapter, '_chat', autospec=True)
    def test_approved_build_is_generated_by_employees_and_verified_by_functional_checks(self, chat):
        slug = self.approved(chat, [DOMAIN])
        calls = chat.call_count
        out = venture.build(self.ws, slug, probe=OBSERVED, runner=unisolated, simulated=True)
        self.assertEqual((out['status'], out['stage']), ('verified', 'build-verified'))
        self.assertEqual(chat.call_count - calls, 4)  # spec, backend, frontend, tests; no repair
        folder = self.root / 'ventures' / slug / 'build'
        results = json.loads((folder / 'results.json').read_text())
        report = results['checks']['first']['report']
        self.assertEqual((report['unit']['run'], report['unit']['passed']), (3, True))
        self.assertEqual([s['passed'] for s in report['smoke']], [True, True, True])
        owners = {f['path']: f['employee'] for f in results['files']}
        self.assertEqual(owners, {'api_spec.json': 'software-architect', 'domain.py': 'software-backend-developer',
                                  'index.html': 'software-frontend-developer', 'test_domain.py': 'software-qa-lead'})
        usage = json.loads((folder / 'usage.json').read_text())['build']
        self.assertEqual(usage['totals']['completion_tokens'], 1200)
        self.assertEqual({r['task_id']: r['latency_seconds'] for r in usage['per_task']}['mvp-backend'], 10.0)
        html = (self.root / 'ventures' / slug / 'report.html').read_text()
        self.assertIn('id="build"', html)
        self.assertIn('test_count_parts_r2', html)
        self.assertGreaterEqual(results['seo']['score'], 70)

    @patch.object(StrataAdapter, '_chat', autospec=True)
    def test_failing_checks_get_one_bounded_swift_repair_by_the_backend_developer(self, chat):
        slug = self.approved(chat, [BROKEN, DOMAIN])
        out = venture.build(self.ws, slug, probe=OBSERVED, runner=unisolated, simulated=True)
        self.assertEqual(out['status'], 'verified')
        self.assertEqual(out['repair'], {'workflow': f'f-{slug}', 'state': 'proposal-only'})
        results = json.loads((self.root / 'ventures' / slug / 'build' / 'results.json').read_text())
        self.assertFalse(results['checks']['first']['report']['unit']['passed'])
        self.assertTrue(results['checks']['after_repair']['report']['unit']['passed'])
        self.assertIn({'task_id': 'mvp-backend-fix', 'path': 'domain.py', 'employee': 'software-backend-developer',
                       'state': 'proposed'}, results['files'])

    @patch.object(StrataAdapter, '_chat', autospec=True)
    def test_still_failing_after_the_single_repair_is_reported_as_failed(self, chat):
        slug = self.approved(chat, [BROKEN, BROKEN])
        out = venture.build(self.ws, slug, probe=OBSERVED, runner=unisolated, simulated=True)
        self.assertEqual((out['status'], out['stage']), ('tests-failed', 'build-failed'))

    @patch.object(StrataAdapter, '_chat', autospec=True)
    def test_blocked_isolation_runs_no_build_inference(self, chat):
        slug = self.approved(chat, [DOMAIN])
        calls = chat.call_count
        out = venture.build(self.ws, slug, probe=lambda: ProbeResult('blocked', 'isolation-checks-failed', ('restricted_mounts',)),
                            runner=unisolated, simulated=True)
        self.assertEqual(out['stage'], 'build-blocked')
        self.assertEqual(chat.call_count, calls)

    @patch.object(StrataAdapter, '_chat', autospec=True)
    def test_file_tasks_need_the_founder_approval_and_their_own_workflow(self, chat):
        chat.side_effect = file_reply([DOMAIN])
        slug = venture.create(self.ws, IDEA)['slug']
        venture.add_evidence(self.ws, slug, SOURCES)
        venture.run(self.ws, slug, simulated=True)
        venture.collect(self.ws, slug, simulated=True)
        owners = {t: {'id': 'x'} for t in ('mvp-spec', 'mvp-backend', 'mvp-frontend', 'mvp-tests')}
        with self.assertRaises(ValueError):
            mvp_build.build_plan(self.ws, slug, self.root / 'ventures' / slug, IDEA, owners)
        plan = {'version': 1, 'synthetic': True, 'workflow_id': 'other-flow', 'venture_approval': slug,
                'artifacts': {'idea': {'text': 'x', 'sha256': __import__('hashlib').sha256(b'x').hexdigest()}},
                'tasks': [mvp_build._task('other-flow', 'mvp-spec', 'architecture', 'api_spec.json', (), ['idea'], 'Spec.', [])]}
        with self.assertRaises(ValueError):
            local_workflow._parse(self.ws, plan)


class StaticPolicyTests(unittest.TestCase):
    def test_validator_rejects_unsafe_or_off_contract_files(self):
        for path, raw in (('domain.py', fence('import os\ndef f(records):\n    return os.listdir()')),
                          ('domain.py', fence('def f(records):\n    return eval("1")')),
                          ('index.html', fence('<html><title>x</title><script src="https://cdn.example/x.js"></script>/api/')),
                          ('api_spec.json', '{"title": "x"}')):
            with self.assertRaises(local_workflow._DraftRejected):
                local_workflow._validated_file(raw, path)
        with self.assertRaisesRegex(local_workflow._DraftRejected, 'count_parts'):
            local_workflow._validated_file(fence('def find_parts(records, model):\n    return []'), 'domain.py', json.dumps(SPEC))
        self.assertIn('domain.py', local_workflow._validated_file(fence(DOMAIN), 'domain.py', json.dumps(SPEC)).decode())

    def test_security_review_flags_inner_html_and_seo_audit_uses_claude_seo_ids(self):
        files = {'api_spec.json': json.dumps(SPEC), 'domain.py': DOMAIN, 'test_domain.py': TESTS,
                 'index.html': PAGE.replace('.textContent =', '.innerHTML =')}
        self.assertEqual([f['severity'] for f in mvp_build.security_review(files)], ['medium'])
        bare = seo_audit.audit('<html><body><p>x</p></body></html>')
        self.assertTrue({'missing-title', 'missing-h1', 'missing-lang', 'missing-doctype'} <= {f['id'] for f in bare['findings']})
        self.assertGreater(seo_audit.audit(PAGE)['score'], bare['score'])

    def test_isolation_binds_only_runtime_subtrees_and_runner_fails_closed(self):
        argv = sandbox_run.plan(Path('/tmp/app'), 'run_checks.py')
        joined = ' '.join(argv)
        self.assertNotIn('--ro-bind /usr /usr', joined)
        self.assertIn('--tmpfs /usr', joined)
        self.assertIn('--remount-ro /usr', joined)
        self.assertIn('--ro-bind /tmp/app /app', joined)
        self.assertIn('--unshare-all', joined)
        with tempfile.TemporaryDirectory() as app:
            Path(app, 'run_checks.py').write_text('raise SystemExit(3)')
            blocked = sandbox_run.run(app, 'run_checks.py', probe=lambda: ProbeResult('blocked', 'sandbox-execution-failed'))
        self.assertEqual(blocked['status'], 'blocked')
        compile(isolation._PROBE, 'probe', 'exec')


if __name__ == '__main__':
    unittest.main()
