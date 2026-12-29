"""Mocked Swift transport tests; no attempt is live inference or functional acceptance."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from aifactory.mcp_server import serve
from aifactory.adapters.strata import StrataAdapter, StrataResult
from aifactory.authorization import authorize
from aifactory.core import LocalFailure


TEXT = 'A fictional prototype displays three blank cards.'


def plan():
    roles = [('extract', 'startup', 'evidence-extraction', []),
             ('technical', 'software', 'architecture', ['extract']),
             ('launch', 'marketing', 'launch', ['technical'])]
    return {'version': 1, 'synthetic': True, 'workflow_id': 'local-fixture',
            'artifacts': {'brief': {'text': TEXT, 'sha256': sha256(TEXT.encode()).hexdigest()}},
            'tasks': [{'task_id': tid, 'workflow_id': 'local-fixture', 'harness': harness, 'role': role,
                       'objective': 'Summarize only the fictional brief.', 'input_artifacts': ['brief'],
                       'evidence_references': ['brief'], 'dependencies': deps,
                       'constraints': ['Draft only.'], 'output_schema': 'draft/v1',
                       'acceptance_criteria': ['Cite the supplied brief.'], 'context_budget': 4096,
                       'output_budget': 512, 'repair_budget': 0, 'escalation_policy': 'persist-only'}
                      for tid, harness, role, deps in roles]}


def invoke(workspace, args):
    from aifactory.local_workflow import WORKFLOW_TOOL, run_workflow
    inputs = [{'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2025-06-18'}},
              {'method': 'notifications/initialized'}, {'id': 2, 'method': 'tools/list'},
              {'id': 3, 'method': 'tools/call', 'params': {'name': 'run_workflow', 'arguments': args}}]
    inp = BytesIO(b''.join(json.dumps({'jsonrpc': '2.0', **row}).encode() + b'\n' for row in inputs)); out = BytesIO()
    serve(inp, out, {'run_workflow': (WORKFLOW_TOOL, lambda row: run_workflow(workspace, row, simulated=True))})
    return [json.loads(line) for line in out.getvalue().splitlines()]


class LocalWorkflowTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(); self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.workspace = authorize(self.root, self.root, scope='prototype', origin='direct', synthetic=True)
        guard = patch('aifactory.adapters.strata._SHARED_ROOT', self.root / 'shared')
        guard.start(); self.addCleanup(guard.stop)

    def reply(self, result):
        self.assertEqual([x['name'] for x in result[1]['result']['tools']], ['run_workflow'])
        content, = result[-1]['result']['content']
        return json.loads(content['text'])

    @patch.object(StrataAdapter, '_chat', autospec=True)
    def test_one_stdio_call_runs_three_tasks_and_resume_does_not_repeat(self, chat):
        chat.return_value = StrataResult('proposed', '{"items":[{"claim":"MOCK TEXT", "evidence_ids":["brief"]}]}',
                                         40, metrics={'completion_tokens': 40, 'finish_reason': 'stop'})
        result = self.reply(invoke(self.workspace, {'action': 'start', 'plan': plan()}))
        self.assertEqual(result['state'], 'proposal-only')
        self.assertEqual([x['task_id'] for x in result['tasks']], ['extract', 'technical', 'launch'])
        self.assertEqual(chat.call_count, 3)
        self.assertNotIn('MOCK TEXT', json.dumps(result))
        self.assertEqual(result['evidence'], 'simulated')
        self.assertIsNone(result['usage']['local_completion_share'])
        resumed = self.reply(invoke(self.workspace, {'action': 'resume', 'workflow_id': 'local-fixture'}))
        self.assertEqual(result, resumed)
        self.assertEqual(chat.call_count, 3)
        proposal = next(self.root.glob('.aifactory-runs/local-workflows/mock/local-fixture/*-proposal.json'))
        proposal.write_text('{}')
        refused = invoke(self.workspace, {'action': 'resume', 'workflow_id': 'local-fixture'})[-1]
        self.assertTrue(refused['result']['isError']); self.assertEqual(chat.call_count, 3)

    @patch.object(StrataAdapter, '_chat', autospec=True)
    def test_uncertain_attempt_stops_all_dispatch_and_is_never_retried(self, chat):
        guard = self.root / 'shared'; guard.mkdir()
        def timeout(*_args):
            (guard / 'in-flight').write_text('pending\n')
            raise LocalFailure('timeout')
        chat.side_effect = timeout
        result = self.reply(invoke(self.workspace, {'action': 'start', 'plan': plan()}))
        self.assertEqual(result['state'], 'blocked'); self.assertEqual(chat.call_count, 1)
        self.assertEqual((guard / 'in-flight').read_text(), 'pending\n')
        (guard / 'in-flight').unlink()  # isolated test marker, not a workflow action
        self.assertEqual(self.reply(invoke(self.workspace, {'action': 'resume', 'workflow_id': 'local-fixture'}))['state'], 'blocked')
        self.assertEqual(chat.call_count, 1)


    @patch.object(StrataAdapter, '_chat', autospec=True)
    def test_invalid_dag_evidence_and_unapproved_code_fail_before_writing(self, chat):
        for variant in ('cycle', 'evidence', 'code'):
            row = plan()
            if variant == 'cycle': row['tasks'][0]['dependencies'] = ['launch']
            if variant == 'evidence': row['artifacts']['brief']['sha256'] = 'f' * 64
            if variant == 'code': row['tasks'][1].update(role='implementation', output_schema='code/v1')
            with self.subTest(variant=variant):
                self.assertEqual(invoke(self.workspace, {'action': 'start', 'plan': row})[-1]['error']['code'], -32602)
                self.assertFalse((self.root / '.aifactory-runs').exists())
        chat.assert_not_called()
