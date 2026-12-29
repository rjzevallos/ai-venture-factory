"""Profiles and the runner's behaviour under them. Both workers are stubs: no attempt here is live inference."""
from hashlib import sha256
from itertools import chain, repeat
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import test_local_workflow as workflow
from aifactory import local_workflow, mcp_server, profiles
from aifactory.adapters import strata
from aifactory.adapters.claude_cli import ClaudeWorker
from aifactory.adapters.strata import StrataAdapter, StrataResult
from aifactory.authorization import authorize
from aifactory.core import InvalidTask, LocalFailure

GOOD = '{"items":[{"claim":"Synthetic claim.","evidence_ids":["brief"]}]}'


def answer(text=GOOD, status='proposed', metrics=True):
    return StrataResult(status, text if status == 'proposed' else None, 9,
                        metrics={'finish_reason': 'stop', 'completion_tokens': 9} if metrics and status == 'proposed' else None)


class Base(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(); self.addCleanup(scratch.cleanup)
        self.root = Path(os.path.realpath(scratch.name)) / 'project'; self.root.mkdir(mode=0o700)
        (self.root / 'project.json').write_text('{"id":"p-20260101-00000000"}')
        self.ws = authorize(self.root, self.root, scope='prototype', origin='direct', synthetic=True)
        for target in (patch.object(strata, '_SHARED_ROOT', self.root.parent / 'shared'),
                       patch.object(StrataAdapter, '_chat', autospec=True, return_value=answer()),
                       patch.object(ClaudeWorker, 'chat', autospec=True, return_value=answer())):
            mock = target.start(); self.addCleanup(target.stop)
            if target.attribute == '_chat': self.swift = mock
            if target.attribute == 'chat': self.opus = mock

    def run_plan(self, action='resume', plan=None, **options):
        args = {'action': 'start', 'plan': plan or workflow.plan()} if action == 'start' else {'action': action, 'workflow_id': 'local-fixture'}
        return local_workflow.run_workflow(self.ws, args, **options)

    def checkpoint(self, mode='live'):
        return self.root / f'.aifactory-runs/local-workflows/{mode}/local-fixture/checkpoint.json'


class ProfileTests(Base):
    def test_catalogue_matches_the_contract(self):
        data = json.loads(profiles.CONFIG.read_text())
        self.assertEqual((data['version'], data['default']), (1, 'opus'))
        self.assertEqual(data['profiles'], {
            'opus': {'director': {'provider': 'claude-subscription', 'model': 'claude-opus-5-6'},
                     'worker': {'provider': 'claude-cli', 'model': 'claude-opus-5-6'}},
            'local': {'director': {'provider': 'gateway', 'model': 'gpt-6.2-sol'},
                      'worker': {'provider': 'strata-local', 'model': 'qwen4-35b-a3b-swift-gsq-rco-iq3_s'}},
            'codex': {'director': {'provider': 'codex-cli', 'model': 'default'},
                      'worker': {'provider': 'strata-local', 'model': 'qwen4-35b-a3b-swift-gsq-rco-iq3_s'}}})

    def test_absent_file_means_local_and_switching_keeps_history(self):
        self.assertEqual(profiles.active(self.ws), 'local')
        self.assertIsInstance(profiles.worker(self.ws), profiles.StrataWorker)
        profiles.initialise(self.ws, 'opus')
        self.assertEqual(profiles.active(self.ws), 'opus')
        with self.assertRaises(profiles.ProfileError): profiles.initialise(self.ws, 'local')
        shown = profiles.switch(self.ws, 'local', 'quota')
        self.assertEqual((shown['active'], shown['previous'], shown['worker']['provider']), ('local', 'opus', 'strata-local'))
        profiles.switch(self.ws, 'local', 'again')  # nothing changes, nothing is recorded
        state = json.loads((self.root / 'profile.json').read_text())
        self.assertEqual([(r['profile'], r['reason']) for r in state['history']], [('opus', 'project created'), ('local', 'quota')])
        self.assertEqual((self.root / 'profile.json').stat().st_mode & 0o777, 0o600)
        worker = profiles.worker(self.ws)
        self.assertEqual((worker.model, worker.provider, worker.file_limit), (strata.MODEL, 'strata-local', 6000))
        profiles.switch(self.ws, 'opus', 'back')
        worker = profiles.worker(self.ws)
        self.assertEqual((worker.model, worker.provider, worker.file_limit), ('claude-opus-5-6', 'claude-cli', 64_000))

    def test_damaged_state_and_invalid_input_fail_closed(self):
        for name, reason in (('gpt', 'x'), (None, 'x'), ('opus', ''), ('opus', 'a\nb'), ('opus', 'x' * 201),
                             ('opus', 'password="synthetic-value"')):
            with self.subTest(name=name, reason=reason), self.assertRaises(profiles.ProfileError):
                profiles.switch(self.ws, name, reason)
        self.assertFalse((self.root / 'profile.json').exists())
        row = {'profile': 'opus', 'at': 'now', 'reason': 'x'}
        for text in ('{', '[]', '{"active":"opus"}', json.dumps({'active': 'local', 'history': [row]}),
                     json.dumps({'active': 'other', 'history': [{**row, 'profile': 'other'}]})):
            (self.root / 'profile.json').write_text(text)
            with self.subTest(text=text), self.assertRaises(profiles.ProfileError): profiles.worker(self.ws)
        (self.root / 'profile.json').unlink(); (self.root / 'project.json').unlink()
        with self.assertRaisesRegex(profiles.ProfileError, 'only a project'): profiles.switch(self.ws, 'opus', 'x')


class RunnerTests(Base):
    def test_every_attempt_records_model_and_profile(self):
        profiles.initialise(self.ws, 'opus')
        view = self.run_plan('start')
        self.assertEqual((view['state'], view['profile'], view['configured_model']), ('proposal-only', 'opus', 'claude-opus-5-6'))
        self.assertEqual({(a['model'], a['profile']) for t in view['tasks'] for a in t['attempts']}, {('claude-opus-5-6', 'opus')})
        self.assertEqual(self.opus.call_args_list[0].kwargs, {'system': 'the evidence-extraction specialist of the startup department'})
        self.swift.assert_not_called()

    def test_quota_pauses_then_the_other_profile_finishes_without_repeating_accepted_work(self):
        profiles.initialise(self.ws, 'opus')
        self.opus.side_effect = [answer(), StrataResult('quota-exhausted')]
        view = self.run_plan('start')
        self.assertEqual((view['state'], self.opus.call_count), ('paused', 2))
        first, second, third = view['tasks']
        self.assertEqual((first['state'], third['state']), ('proposed', 'pending'))
        self.assertEqual((second['state'], second['reason'], second['profile']), ('paused', 'quota-exhausted', 'opus'))
        saved = json.loads(self.checkpoint().read_text()); accepted = (self.checkpoint().parent / 'extract-proposal.json').read_bytes()
        self.assertEqual(set(saved['records']), {'extract'})
        pause, = saved['pauses']
        self.assertEqual({k: pause[k] for k in ('task_id', 'profile', 'reason')},
                         {'task_id': 'technical', 'profile': 'opus', 'reason': 'quota-exhausted'})
        self.assertEqual(pause['attempts'][0]['reason'], 'quota-exhausted')
        self.assertEqual(self.run_plan('status')['state'], 'paused')

        profiles.switch(self.ws, 'local', 'subscription limit')
        view = self.run_plan()
        self.assertEqual((view['state'], self.opus.call_count, self.swift.call_count), ('proposal-only', 2, 2))
        self.assertEqual([t['attempts'][0]['profile'] for t in view['tasks']], ['opus', 'local', 'local'])
        self.assertEqual((self.checkpoint().parent / 'extract-proposal.json').read_bytes(), accepted)
        self.assertEqual(json.loads(self.checkpoint().read_text())['records']['extract'], saved['records']['extract'])
        self.assertEqual(len(view['pauses']), 1)

    def test_a_switch_during_a_batch_applies_to_the_next_one_and_labels_stay_true(self):
        profiles.initialise(self.ws, 'opus')
        def switching(*_args, **_options):
            profiles.switch(self.ws, 'local', 'founder command')
            return answer()
        self.opus.side_effect = switching
        view = self.run_plan('start'); self.swift.assert_not_called()
        self.assertEqual({(a['model'], a['profile']) for t in view['tasks'] for a in t['attempts']}, {('claude-opus-5-6', 'opus')})

    def test_login_pause_resumes_under_the_same_profile(self):
        profiles.initialise(self.ws, 'opus')
        self.opus.side_effect = [StrataResult('login-required'), StrataResult('login-required'), answer(), answer(), answer()]
        self.assertEqual(self.run_plan('start')['tasks'][0]['reason'], 'login-required')
        self.assertEqual((self.run_plan()['state'], self.opus.call_count), ('paused', 2))
        view = self.run_plan()
        self.assertEqual((view['state'], len(view['pauses']), self.opus.call_count), ('proposal-only', 2, 5))

    def test_a_refused_repair_keeps_the_rejected_attempt_and_its_usage(self):
        profiles.initialise(self.ws, 'opus')
        plan = workflow.plan(); plan['tasks'] = plan['tasks'][:1]; plan['tasks'][0]['repair_budget'] = 1
        self.opus.side_effect = [answer('{"items":[]}'), StrataResult('quota-exhausted'), answer()]
        view = self.run_plan('start', plan)
        self.assertEqual((view['state'], view['usage']['completion_tokens']), ('paused', 9))
        self.assertEqual([a['outcome'] for a in view['pauses'][0]['attempts']], ['rejected', 'blocked'])
        view = self.run_plan()
        self.assertEqual((view['state'], view['usage']['completion_tokens']), ('proposal-only', 18))

    def test_uncertain_failures_block_and_switching_does_not_resume_them(self):
        for failure in (StrataResult('timeout'), StrataResult('claude-outcome-uncertain'), LocalFailure('claude-state-unverified'), KeyboardInterrupt()):
            with self.subTest(failure=failure):
                self.doCleanups(); self.setUp()
                profiles.initialise(self.ws, 'opus')
                self.opus.side_effect = [answer(), failure]
                if isinstance(failure, KeyboardInterrupt):
                    with self.assertRaises(KeyboardInterrupt): self.run_plan('start')
                else:
                    self.assertEqual(self.run_plan('start')['state'], 'blocked')
                before = self.checkpoint().read_bytes()
                profiles.switch(self.ws, 'local', 'try the other one')
                view = self.run_plan()
                self.assertEqual((view['state'], view['tasks'][2]['state']), ('blocked', 'pending'))
                self.assertNotIn('pauses', view); self.swift.assert_not_called()
                self.assertEqual((self.opus.call_count, self.checkpoint().read_bytes()), (2, before))

    def test_a_local_server_that_is_off_pauses_and_one_that_failed_after_the_request_blocks(self):
        self.swift.side_effect = LocalFailure('local-unavailable')
        view = self.run_plan('start')
        self.assertEqual((view['state'], view['tasks'][0]['reason']), ('paused', 'local-unavailable'))
        profiles.switch(self.ws, 'opus', 'the local server is off')
        self.assertEqual(self.run_plan()['state'], 'proposal-only')
        self.doCleanups(); self.setUp()

        def lost(*_):  # the request left: its marker stays, so nobody knows what the server did
            marker = strata._SHARED_ROOT / 'in-flight'; marker.parent.mkdir(exist_ok=True); marker.write_text('pending\n')
            raise LocalFailure('local-unavailable')
        self.swift.side_effect = lost
        view = self.run_plan('start')
        self.assertEqual((view['state'], view['tasks'][0]['state']), ('blocked', 'blocked')); self.assertNotIn('pauses', view)
        calls = self.swift.call_count
        self.assertEqual((self.run_plan()['state'], self.swift.call_count), ('blocked', calls))

    def test_each_worker_has_its_own_in_flight_marker(self):
        profiles.initialise(self.ws, 'opus')
        shared = strata._SHARED_ROOT / 'in-flight'; shared.parent.mkdir(); shared.write_text('pending\n')
        self.assertEqual(self.run_plan('start')['state'], 'proposal-only')
        self.doCleanups(); self.setUp(); profiles.initialise(self.ws, 'opus')
        own = ClaudeWorker().marker(self.ws); own.parent.mkdir(parents=True, mode=0o700); own.write_text('pending\n')
        view = self.run_plan('start')
        self.assertEqual((view['state'], view['shared_guard_clear'], self.opus.call_count), ('blocked', False, 0))

    def test_pauses_are_bounded_and_validated(self):
        profiles.initialise(self.ws, 'opus')
        self.opus.return_value = StrataResult('quota-exhausted'); self.opus.side_effect = None
        self.run_plan('start')
        for _ in range(20): self.run_plan()
        state = json.loads(self.checkpoint().read_text()); self.assertEqual(len(state['pauses']), 16)
        for damage in ([], [{'task_id': 'other', 'profile': 'opus', 'reason': 'x', 'at': 'x'}], [{'task_id': 'extract'}], 'x'):
            self.checkpoint().write_text(json.dumps({**state, 'pauses': damage}))
            with self.subTest(damage=damage), self.assertRaises(ValueError): self.run_plan('status')

    def test_a_checkpoint_from_before_profiles_still_loads(self):
        self.run_plan('start'); state = json.loads(self.checkpoint().read_text())
        for row in state['records'].values():
            row.pop('profile'); attempt, = row['attempts']; attempt.pop('profile'); attempt.pop('receipt_sha256')
            attempt['receipt_sha256'] = local_workflow._hash(local_workflow._encode(attempt))
        self.checkpoint().write_text(json.dumps(state))
        self.assertEqual(self.run_plan()['state'], 'proposal-only'); self.assertEqual(self.swift.call_count, 3)

    def test_events_follow_the_checkpoint_and_simulation_shows_nothing(self):
        profiles.initialise(self.ws, 'opus'); seen = []
        def record(name):
            def event(ws, *details):
                state = json.loads(self.checkpoint().read_text())
                task = details[0] if name == 'paused' else details[1]
                seen.append((name, task, state['records'].get(task, {}).get('state')))
                raise RuntimeError('an observer never affects the run')
            return event
        with patch.multiple('aifactory.floor', **{n: record(n) for n in ('task_started', 'task_accepted', 'task_blocked', 'paused')}):
            self.opus.side_effect = [answer(), StrataResult('quota-exhausted')]
            self.assertEqual(self.run_plan('start')['state'], 'paused')
            self.assertEqual(seen, [('task_started', 'extract', 'claimed'), ('task_accepted', 'extract', 'proposed'),
                                    ('task_started', 'technical', 'claimed'), ('paused', 'technical', None)])
            seen.clear(); self.opus.side_effect = [StrataResult('timeout')]
            self.run_plan(); self.run_plan('status')
            self.assertEqual(seen, [('task_started', 'technical', 'claimed'), ('task_blocked', 'technical', 'blocked')])
            seen.clear(); self.opus.side_effect = None; self.opus.return_value = answer()
            self.run_plan('start', simulated=True); self.assertEqual(seen, [])


class DynamicTests(Base):
    """`company` and `venture` belong to other contracts; only the calls the runner makes are stubbed."""

    def setUp(self):
        super().setUp()
        for target in (patch('aifactory.company.workflow_roles', return_value={'game-design': {'level-designer'}}),
                       patch('aifactory.venture.require_build_approval', return_value={})):
            mock = target.start(); self.addCleanup(target.stop)
            if target.attribute == 'require_build_approval': self.approval = mock

    def plan(self, *contracts, **task):
        plan = workflow.plan(); base = {**plan['tasks'][0], 'harness': 'game-design', 'role': 'level-designer', **task}
        plan['tasks'] = [dict(base)]
        if contracts:
            plan['venture_approval'] = 'demo-venture'
            plan['tasks'] = [dict(base, task_id=f't{n}', output_schema='file/v1', contract=contract,
                                  dependencies=[f't{n - 1}'] if n else []) for n, contract in enumerate(contracts)]
        return plan

    def test_a_declared_role_drafts_and_an_undeclared_one_is_refused(self):
        self.assertEqual(self.run_plan('start', self.plan())['state'], 'proposal-only')
        for change in ({'role': 'other'}, {'harness': 'other'}, {'harness': 'Bad Name'}, {'role': ['x']},
                       {'harness': 'startup', 'role': 'level-designer'}):
            with self.subTest(change=change), self.assertRaisesRegex(InvalidTask, 'unknown harness or role'):
                self.run_plan('start', self.plan(**change))
        for change in ({'output_schema': 'check/v1'}, {'output_schema': 'code/v1', 'contract': {}}):
            with self.subTest(change=change), self.assertRaisesRegex(InvalidTask, 'only draft or write files'):
                self.run_plan('start', self.plan(**change))

    def test_typed_files_need_approval_a_known_type_and_its_own_validator(self):
        text = '# Level one\n\nA short synthetic description of the first level and what the player learns in it.\n'
        contract = {'path': 'level-one.md', 'type': 'doc/markdown'}
        with patch('aifactory.deliverables.TYPES', {'doc/markdown': {'max_bytes': 16000, 'rules': 'SYNTHETIC-RULE'}}), \
                patch('aifactory.deliverables.check_path', side_effect=lambda kind, path: [] if path.endswith('.md') else ['no']), \
                patch('aifactory.deliverables.check', return_value=[]) as check:
            for bad in ({'path': 'x.exe', 'type': 'doc/markdown'}, {'path': 'x.md', 'type': 'unknown'}, {'path': 'x.md', 'type': []},
                        {**contract, 'more': 1}, {'path': 'domain.py'}):
                with self.subTest(bad=bad), self.assertRaises(InvalidTask): self.run_plan('start', self.plan(bad))
            plan = self.plan(contract); plan.pop('venture_approval')
            with self.assertRaises(InvalidTask): self.run_plan('start', plan)
            self.approval.side_effect = ValueError('founder approval missing')
            with self.assertRaisesRegex(InvalidTask, 'founder approval'): self.run_plan('start', self.plan(contract))
            self.approval.side_effect = None
            plan = self.plan(contract, {'path': 'level-two.md', 'type': 'doc/markdown'}, repair_budget=1)
            check.side_effect = [['Needs a heading.'], [], []]
            self.swift.return_value = answer(f'```markdown\n{text}```')
            view = self.run_plan('start', plan)
            self.assertEqual((view['state'], view['tasks'][0]['repair_attempts']), ('proposal-only', 1))
            self.assertEqual(view['tasks'][0]['attempts'][0]['validator_error'], 'file-contract: Needs a heading.')
            self.assertIn('SYNTHETIC-RULE Keep it under 6000 bytes', self.swift.call_args_list[0].args[2])
            self.assertEqual(check.call_args.args[0], 'doc/markdown')
            self.assertEqual(check.call_args.kwargs, {'siblings': {'level-one.md': text.strip()}})

    def test_a_larger_worker_writes_larger_files_and_a_small_one_waits_instead_of_losing_the_task(self):
        profiles.initialise(self.ws, 'opus')
        with patch('aifactory.deliverables.TYPES', {'doc/markdown': {'max_bytes': 16000, 'rules': 'Write.'}}), \
                patch('aifactory.deliverables.check_path', return_value=[]), patch('aifactory.deliverables.check', return_value=[]):
            plan = self.plan({'path': 'a.md', 'type': 'doc/markdown'}, {'path': 'b.md', 'type': 'doc/markdown'})
            self.opus.side_effect = [answer('```\n' + 'long text ' * 1500 + '\n```'), StrataResult('quota-exhausted'), answer('```\nshort\n```')]
            self.assertEqual(self.run_plan('start', plan)['state'], 'paused')
            profiles.switch(self.ws, 'local', 'limit')
            view = self.run_plan(); self.swift.assert_not_called()
            self.assertEqual((view['state'], view['tasks'][1]['reason']), ('paused', 'profile-context-exceeded'))
            profiles.switch(self.ws, 'opus', 'limit reset')
            self.assertEqual(self.run_plan()['state'], 'proposal-only')


class ServerTests(Base):
    def test_schema_uses_id_patterns_and_offers_the_venture_action(self):
        schema = local_workflow.WORKFLOW_TOOL['inputSchema']['properties']
        task = schema['plan']['properties']['tasks']['items']['properties']
        for key in ('harness', 'role'):
            self.assertNotIn('enum', task[key]); self.assertEqual(task[key], task['task_id'])
        self.assertIn('venture', schema['action']['enum']); self.assertEqual(schema['phase']['enum'], ['plan', 'build'])

    def test_venture_action_starts_and_resumes_the_stored_plan(self):
        from aifactory import venture
        with patch.object(venture, 'plan', return_value=workflow.plan()) as stored:
            args = {'action': 'venture', 'slug': 'demo-venture', 'phase': 'plan'}
            first = local_workflow.run_workflow(self.ws, args)
            self.assertEqual((first['state'], self.swift.call_count), ('proposal-only', 3))
            self.assertEqual(local_workflow.run_workflow(self.ws, args), first); self.assertEqual(self.swift.call_count, 3)
            stored.side_effect = venture.VentureError('record research sources first')
            with self.assertRaisesRegex(InvalidTask, 'research sources'): local_workflow.run_workflow(self.ws, args)
        with patch.object(venture, 'build', return_value={'slug': 'demo-venture', 'stage': 'build-verified'}) as build:
            self.assertEqual(local_workflow.run_workflow(self.ws, {**args, 'phase': 'build'})['stage'], 'build-verified')
            build.assert_called_once_with(self.ws, 'demo-venture', simulated=False)
            build.side_effect = venture.VentureError('requires the founder approval')
            with self.assertRaisesRegex(InvalidTask, 'founder approval'): local_workflow.run_workflow(self.ws, {**args, 'phase': 'build'})
        for bad in ({'slug': '../x'}, {'phase': 'approve'}, {'plan': {}}):
            with self.subTest(bad=bad), self.assertRaises(InvalidTask): local_workflow.run_workflow(self.ws, {**args, **bad})

    def test_plan_limit_is_exact(self):
        plan = workflow.plan(); text = 'x' * 2600; digest = sha256(text.encode()).hexdigest()
        plan['artifacts'].update({f'a{n}': {'text': text, 'sha256': digest} for n in range(11)})
        self.assertGreater(len(local_workflow._encode(plan)), 14_000)
        self.assertLess(len(local_workflow._encode(plan)), 32_000 + 1); local_workflow._parse(self.ws, plan)
        plan['artifacts']['b'] = {'text': text, 'sha256': digest}; self.assertGreater(len(local_workflow._encode(plan)), 32_000)
        with self.assertRaises(ValueError): local_workflow._parse(self.ws, plan)

    def test_twelve_paused_tasks_with_long_ids_fit_one_frame(self):
        profiles.initialise(self.ws, 'opus')
        plan = workflow.plan(); sample = plan['tasks'][0]; text = workflow.TEXT; digest = sha256(text.encode()).hexdigest()
        names = [f'evidence-reference-number-{n:02d}-abc' for n in range(16)]
        plan['artifacts'] = {name: {'text': text, 'sha256': digest} for name in names}
        plan['tasks'] = [dict(sample, task_id=f'synthetic-task-identifier-{n:02d}-ab', repair_budget=1, input_artifacts=names,
                              evidence_references=names) for n in range(12)]
        good = GOOD.replace('brief', names[0])
        self.opus.side_effect = chain([answer('{"items":[]}'), answer(good)] * 11, repeat(StrataResult('quota-exhausted')))
        self.run_plan('start', plan)
        for _ in range(20): view = self.run_plan()
        self.assertEqual((view['state'], len(view['pauses'])), ('paused', 16))
        self.assertGreater(len(json.dumps(view)), 16_384)
        small = local_workflow.compact_workflow_view(view)
        self.assertLess(len(mcp_server._json(small)), 16_384)
        self.assertEqual(small['tasks'][11]['reason'], 'quota-exhausted'); self.assertEqual(len(small['tasks']), 12)
        self.assertLess(self.checkpoint().stat().st_size, local_workflow.CHECKPOINT_LIMIT)

    def test_an_oversized_build_summary_is_reduced_not_lost(self):
        small = local_workflow.compact_workflow_view({'stage': 'build-failed', 'deliverables': ['x' * 9000, 'y' * 9000]})
        self.assertEqual((small['stage'], small['detail']['omitted']), ('build-failed', ['deliverables']))

    def talk(self, args, project=None):
        import io
        rows = [{'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2025-06-18'}}, {'method': 'notifications/initialized'},
                {'id': 2, 'method': 'tools/list'}, {'id': 3, 'method': 'tools/call', 'params': {'name': 'company_skills', 'arguments': args}}]
        out = io.BytesIO()
        tools = {'run_workflow': (local_workflow.WORKFLOW_TOOL, lambda _: {})}
        if project is not None:
            tools['company_skills'] = (mcp_server._SKILLS_TOOL, lambda given: mcp_server.company_skills(project, given))
        mcp_server.serve(io.BytesIO(b''.join(json.dumps({'jsonrpc': '2.0', **r}).encode() + b'\n' for r in rows)), out, tools)
        return [json.loads(line) for line in out.getvalue().splitlines()][1:]

    def test_company_skills_exists_only_for_a_project_server(self):
        listed, refused = self.talk({'action': 'status'})
        self.assertEqual([t['name'] for t in listed['result']['tools']], ['run_workflow']); self.assertEqual(refused['error']['code'], -32602)
        project = object()
        with patch('aifactory.skill_acquisition.tool', return_value={'skills': []}) as tool:
            listed, reply = self.talk({'action': 'search', 'competency': 'level design'}, project)
            self.assertEqual([t['name'] for t in listed['result']['tools']], ['run_workflow', 'company_skills'])
            self.assertEqual(json.loads(reply['result']['content'][0]['text']), {'skills': []})
            tool.assert_called_once_with(project, {'action': 'search', 'competency': 'level design'})
            tool.side_effect = ValueError('no verified skill has that name')
            _, reply = self.talk({'action': 'status'}, project)
            self.assertEqual(reply['error']['message'], 'no verified skill has that name')
            tool.reset_mock()
            for bad in ({'action': 'status', 'approve': 'x'}, {'action': 1}, {'action': 'author', 'content': 'x' * 12_001}):
                self.assertEqual(self.talk(bad, project)[1]['error']['code'], -32602)
            tool.assert_not_called()


if __name__ == '__main__':
    unittest.main()
