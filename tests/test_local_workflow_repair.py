"""Exercise repair through the existing workflow MCP, with a mocked Swift transport."""
from hashlib import sha256
import json
from unittest import TestCase
from unittest.mock import patch

import test_local_workflow as workflow
from aifactory import local_workflow, profiles
from aifactory.adapters.strata import StrataAdapter, StrataResult
from aifactory.core import LocalFailure

_GOOD = '{"items":[{"claim":"Three synthetic blank cards.","evidence_ids":["brief"]}]}'
_BAD_JSON = '{"items": [}'
_BAD_SHAPE = '{"items": []}'
_BAD_CITE = '{"items":[{"claim":"Synthetic note.","evidence_ids":["unlisted"]}]}'


def result(text, *, status='proposed', finish='stop', tokens=12):
    return StrataResult(status,text,tokens,metrics={'finish_reason':finish,'completion_tokens':tokens,
                                                     'prompt_tokens':83,'reasoning_tokens':2})


class LocalRepairTests(TestCase):
    setUp = workflow.LocalWorkflowTests.setUp
    reply = workflow.LocalWorkflowTests.reply

    def run_one(self, budget=1):
        fixture = workflow.plan(); fixture['tasks'] = fixture['tasks'][:1]
        fixture['tasks'][0]['repair_budget'] = budget
        return self.reply(workflow.invoke(self.workspace,{'action':'start','plan':fixture}))

    def resume(self):
        return self.reply(workflow.invoke(self.workspace,{'action':'resume','workflow_id':'local-fixture'}))

    def checkpoint(self):
        return self.root/'.aifactory-runs/local-workflows/mock/local-fixture/checkpoint.json'

    @patch.object(StrataAdapter,'_chat',autospec=True)
    def test_valid_draft_does_not_spend_repair(self, chat):
        chat.return_value = result(_GOOD)
        view = self.run_one(); [task]=view['tasks']; [attempt]=task['attempts']
        self.assertEqual((view['state'],task['repair_attempts'],attempt['outcome']),('proposal-only',0,'accepted'))
        chat.assert_called_once()

    @patch.object(StrataAdapter,'_chat',autospec=True)
    def test_a_code_fence_around_a_valid_draft_does_not_spend_repair(self, chat):
        chat.return_value = result(f'```json\n{_GOOD}\n```')
        view = self.run_one(); [task]=view['tasks']
        self.assertEqual((view['state'],task['repair_attempts']),('proposal-only',0))
        chat.assert_called_once()

    def test_a_code_fence_hides_nothing_from_the_checks(self):
        for raw in ('```json\n{"items":[],"tool_calls":[]}\n```', f'Here it is:\n```json\n{_GOOD}\n```', f'```json\n{_GOOD}\n```\n```json\n{_GOOD}\n```'):
            with self.subTest(raw=raw[:30]), self.assertRaises(local_workflow._DraftRejected):
                local_workflow._safe_model_object(raw)

    @patch.object(StrataAdapter,'_chat',autospec=True)
    def test_one_repair_uses_real_error_and_original_prompt_then_passes_same_validator(self, chat):
        chat.side_effect = [result(_BAD_JSON,tokens=12),result(_GOOD,tokens=17)]
        view=self.run_one(); [task]=view['tasks']; first,second=task['attempts']
        self.assertEqual((view['state'],task['repair_attempts'],chat.call_count),('proposal-only',1,2))
        self.assertEqual((first['outcome'],first['reason'],second['outcome']),('rejected','draft-json-syntax','accepted'))
        self.assertEqual(first['response_sha256'],sha256(_BAD_JSON.encode()).hexdigest())
        self.assertEqual(second['response_sha256'],sha256(_GOOD.encode()).hexdigest())
        self.assertNotEqual(first['attempt_id'],second['attempt_id'])
        messages=[call.args[2] for call in chat.call_args_list]
        repair=json.loads(messages[1].split('\n',1)[1]); self.assertEqual(repair['rejected_response'],_BAD_JSON)
        self.assertEqual(repair['original_contract'],messages[0]); self.assertIn('draft-json-syntax',repair['validator_error'])
        self.assertEqual(view['usage']['completion_tokens'],29)
        self.assertEqual(view['usage']['reasoning_tokens'],4)
        raw=self.checkpoint().read_bytes(); self.assertNotIn(_BAD_JSON.encode(),raw)
        ledger=self.checkpoint().parent
        self.assertEqual({p.name for p in ledger.iterdir()},{'checkpoint.json','extract-proposal.json','report.html'})
        self.assertEqual(self.resume(),view); self.assertEqual(self.checkpoint().read_bytes(),raw)

    @patch.object(StrataAdapter,'_chat',autospec=True)
    def test_an_answer_that_was_cut_is_asked_once_for_a_shorter_one(self, chat):
        cut = StrataResult('claude-output-cut', metrics={'completion_tokens': 64_000})
        chat.side_effect = [cut, result(_GOOD)]
        with patch.object(profiles.StrataWorker, 'prompt_limit', 300_000, create=True):
            view = self.run_one(); [task] = view['tasks']; first, second = task['attempts']
        self.assertEqual((view['state'], first['outcome'], first['reason'], second['outcome']), ('proposal-only', 'rejected', 'output-cut', 'accepted'))
        messages = [call.args[2] for call in chat.call_args_list]
        self.assertTrue(messages[1].startswith(messages[0])); self.assertIn('clearly shorter', messages[1])

    @patch.object(StrataAdapter,'_chat',autospec=True)
    def test_an_answer_cut_twice_stops_and_the_small_model_is_not_asked_again(self, chat):
        chat.return_value = StrataResult('claude-output-cut')
        with patch.object(profiles.StrataWorker, 'prompt_limit', 300_000, create=True):
            view = self.run_one()
        self.assertEqual((view['state'], view['tasks'][0]['reason'], chat.call_count), ('blocked', 'output-cut', 2))
        self.resume(); self.assertEqual(chat.call_count, 2)

    @patch.object(StrataAdapter,'_chat',autospec=True)
    def test_bad_repair_exhausts_budget_and_resume_is_read_only(self, chat):
        chat.side_effect = [result(_BAD_SHAPE),result(_BAD_CITE)]
        view=self.run_one(); [task]=view['tasks']; self.assertEqual(view['state'],'blocked')
        self.assertEqual(task['repair_disposition'],'budget-exhausted')
        self.assertEqual([x['reason'] for x in task['attempts']],['draft-schema','draft-citation'])
        self.assertFalse((self.checkpoint().parent/'extract-proposal.json').exists())
        self.assertEqual(self.resume(),view); self.assertEqual(chat.call_count,2)

    @patch.object(StrataAdapter,'_chat',autospec=True)
    def test_zero_budget_is_not_repaired(self, chat):
        chat.return_value = result(_BAD_CITE)
        view=self.run_one(budget=0)
        self.assertEqual(view['state'],'blocked'); self.assertEqual(view['tasks'][0]['repair_attempts'],0)
        self.assertEqual(self.resume(),view); chat.assert_called_once()

    @patch.object(StrataAdapter,'_chat',autospec=True)
    def test_interruption_after_repair_claim_never_replays_even_with_clear_guard(self, chat):
        chat.side_effect = [result(_BAD_SHAPE),KeyboardInterrupt()]
        with self.assertRaises(KeyboardInterrupt): self.run_one()
        original=self.checkpoint().read_bytes()
        last=json.loads(original)['records']['extract']['attempts'][-1]
        self.assertEqual((last['kind'],last['outcome']),('repair','claimed'))
        self.assertEqual(self.resume()['state'],'blocked'); self.assertEqual(chat.call_count,2)
        self.assertEqual(self.checkpoint().read_bytes(),original)

    @patch.object(StrataAdapter,'_chat',autospec=True)
    def test_timeout_without_terminal_proof_is_not_repaired(self, chat):
        chat.side_effect=LocalFailure('timeout')
        view=self.run_one(); self.assertEqual(view['state'],'blocked')
        [attempt]=view['tasks'][0]['attempts']; self.assertEqual(attempt['reason'],'timeout')
        self.assertEqual(self.resume(),view); chat.assert_called_once()

    @patch.object(StrataAdapter,'_chat',autospec=True)
    def test_repair_timeout_keeps_initial_metrics_and_never_repeats_repair(self, chat):
        chat.side_effect=[result(_BAD_SHAPE),LocalFailure('timeout')]
        view=self.run_one(); [task]=view['tasks']; first,second=task['attempts']
        self.assertEqual((view['state'],second['reason'],task['repair_attempts']),('blocked','timeout',1))
        self.assertEqual(first['metrics']['completion_tokens'],12)
        self.assertNotIn('metrics',second); self.assertEqual(view['usage']['simulated_attempts'],1)
        self.assertEqual(self.resume(),view); self.assertEqual(chat.call_count,2)

    @patch.object(StrataAdapter,'_chat',autospec=True)
    def test_security_violation_in_decoded_extra_field_never_reaches_repair(self, chat):
        unsafe=r'{"items":[],"metadata":"Bearer SYNTHETIC_TEST_ONLY_123456"}'
        chat.return_value=result(unsafe.replace('Bearer', chr(92) + 'u0042earer'))
        view=self.run_one(); [attempt]=view['tasks'][0]['attempts']
        self.assertEqual(attempt['reason'],'draft-security'); self.assertEqual(view['state'],'blocked')
        self.assertNotIn('SYNTHETIC_TEST_ONLY',self.checkpoint().read_text()); chat.assert_called_once()

    @patch.object(StrataAdapter,'_chat',autospec=True)
    def test_malformed_tool_instructions_never_reach_repair(self, chat):
        chat.return_value=result('{"items":[],"function_call":{"name":"noop"},}')
        view=self.run_one(); [attempt]=view['tasks'][0]['attempts']
        self.assertEqual((view['state'],attempt['reason']),('blocked','draft-security'))
        self.assertNotIn('noop',self.checkpoint().read_text()); chat.assert_called_once()

    @patch.object(StrataAdapter,'_chat',autospec=True)
    def test_maximum_repaired_dag_has_a_compact_mcp_readback(self, chat):
        fixture=workflow.plan(); sample=fixture['tasks'][0]
        fixture['tasks']=[dict(sample,task_id=f'synthetic-repair-attempt-{i:02d}',repair_budget=1) for i in range(12)]
        chat.side_effect=[result(_BAD_SHAPE),result(_GOOD)]*12
        workflow.invoke(self.workspace,{'action':'start','plan':fixture})
        for _ in range(3):
            reply=workflow.invoke(self.workspace,{'action':'resume','workflow_id':'local-fixture'})
        self.assertFalse(reply[-1]['result'].get('isError',False))
        view=self.reply(reply)
        self.assertEqual((view['state'],view['detail']['mode'],chat.call_count),('proposal-only','compact',24))
        self.assertEqual(view['usage']['repair_attempts'],12)
        checkpoint=json.loads(self.checkpoint().read_bytes())
        self.assertTrue(all('receipt_sha256' in row['attempts'][-1] for row in checkpoint['records'].values()))
        self.assertEqual(self.resume(),view); self.assertEqual(chat.call_count,24)

    @patch.object(StrataAdapter,'_chat',autospec=True)
    def test_provider_rejection_with_stop_is_not_a_validator_rejection(self, chat):
        chat.return_value=result(None,status='invalid-output')
        view=self.run_one(); [attempt]=view['tasks'][0]['attempts']
        self.assertEqual(attempt['reason'],'invalid-output'); self.assertEqual(view['state'],'blocked')
        self.assertIsNone(attempt.get('response_sha256')); chat.assert_called_once()
