"""Claude employee adapter: a stub executable for the contract, and the real binary against a loopback fake API.

No test reaches the service or uses a real login; live subscription behaviour is not verified here."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

import scripted_gateway
from aifactory import core, settings
from aifactory.adapters import claude_cli
from aifactory.adapters.claude_cli import MODEL, ClaudeWorker
from aifactory.authorization import authorize
from aifactory.core import LocalFailure

ZERO = {'input_tokens': 0, 'output_tokens': 0, 'cache_creation_input_tokens': 0, 'cache_read_input_tokens': 0}
STUB = '''#!/usr/bin/python3 -I
import json, os, pathlib, sys, time
here = pathlib.Path(__file__).resolve().parent
(here / 'seen.json').write_text(json.dumps({'argv': sys.argv[1:], 'env': dict(os.environ), 'stdin': sys.stdin.read(),
                                            'cwd': os.listdir('.'), 'pid': os.getpid()}))
plan = json.loads((here / 'plan.json').read_text())
sys.stderr.write('stderr is never read'); sys.stderr.flush()
sys.stdout.write(plan['out']); sys.stdout.flush()
time.sleep(plan.get('sleep', 0))
sys.exit(plan.get('code', 0))
'''


def stream(final=None, *, init=None, message=None, extra=()):
    """The event shapes observed from Claude Code 2.1.356."""
    good = {'type': 'result', 'subtype': 'success', 'is_error': False, 'api_error_status': None, 'num_turns': 1,
            'stop_reason': 'end_turn', 'terminal_reason': 'completed', 'result': 'HELLO', 'begun_message_ids': ['m'],
            'modelUsage': {MODEL: {}}, 'usage': {'input_tokens': 10, 'output_tokens': 7, 'cache_creation_input_tokens': 2,
                                                 'cache_read_input_tokens': 3, 'output_tokens_details': {'thinking_tokens': 4}}}
    return [{'type': 'system', 'subtype': 'init', 'model': MODEL, 'tools': [], 'apiKeySource': 'none',
             'served_by_anthropic': True, **(init or {})}, *extra,
            {'type': 'assistant', 'message': {'model': MODEL}, **(message or {})}, {**good, **(final or {})}]


def refusal(error, status, **final):
    return stream({'is_error': True, 'api_error_status': status, 'terminal_reason': 'api_error', 'begun_message_ids': [],
                   'modelUsage': {}, 'usage': ZERO, 'stop_reason': 'stop_sequence', 'result': 'refused', **final},
                  message={'message': {'model': '<synthetic>'}, 'error': error})


class Base(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(); self.addCleanup(scratch.cleanup)
        self.root = Path(os.path.realpath(scratch.name)) / 'project'
        self.root.mkdir(mode=0o700)
        self.home = self.root / '.claude-home'; self.home.mkdir(mode=0o700)
        self.ws = authorize(self.root, self.root, scope='prototype', origin='direct', synthetic=True)
        self.marker = ClaudeWorker().marker(self.ws)
        # Each project with its own login, also in the processes that a test starts; the shared login has its own test.
        config = self.root.parent / 'config.toml'; config.write_text('claude_login = "project"\n')
        for target in (patch.object(settings, 'CLAUDE_LOGIN', 'project'), patch.dict(os.environ, {'AIFACTORY_CONFIG': str(config)})):
            target.start(); self.addCleanup(target.stop)


class OutcomeTests(unittest.TestCase):
    def outcome(self, events, code=0):
        return claude_cli._outcome(events, code, 1.5).status

    def test_a_complete_answer_is_proposed_with_measured_counters(self):
        result = claude_cli._outcome(stream(), 0, 1.5)
        self.assertEqual((result.status, result.proposal_json), ('proposed', 'HELLO'))
        self.assertEqual(result.metrics, {'latency_seconds': 1.5, 'finish_reason': 'stop', 'prompt_tokens': 15,
                                          'completion_tokens': 7, 'reasoning_tokens': 4})

    def test_quota_and_login_need_proof_that_nothing_was_generated(self):
        self.assertEqual(self.outcome(refusal('rate_limit', 429), 1), 'quota-exhausted')
        self.assertEqual(self.outcome(refusal('authentication_failed', None), 1), 'login-required')
        self.assertEqual(self.outcome(refusal('authentication_failed', 401), 1), 'login-required')
        doubts = {'message begun': {'begun_message_ids': ['m']}, 'begun unknown': {'begun_message_ids': None},
                  'usage': {'usage': {**ZERO, 'output_tokens': 1}}, 'usage unknown': {'usage': None},
                  'model used': {'modelUsage': {MODEL: {}}}, 'not an error': {'is_error': None}}
        for error, status in (('rate_limit', 429), ('authentication_failed', 401)):
            for name, change in doubts.items():
                with self.subTest(error=error, doubt=name):
                    self.assertEqual(self.outcome(refusal(error, status, **change), 1), 'claude-outcome-uncertain')
            self.assertEqual(self.outcome(refusal(error, status), 0), 'claude-outcome-uncertain')
            partial = refusal(error, status); partial.insert(1, {'type': 'assistant', 'message': {'model': MODEL}})
            self.assertEqual(self.outcome(partial, 1), 'claude-outcome-uncertain')
            began = refusal(error, status); began.insert(1, {'type': 'stream_event', 'event': {'type': 'message_start'}})
            self.assertEqual(self.outcome(began, 1), 'claude-outcome-uncertain')
            retried = refusal(error, status); retried.insert(1, {'type': 'system', 'subtype': 'api_retry', 'error_status': None})
            self.assertEqual(self.outcome(retried, 1), 'claude-outcome-uncertain')

    def test_other_errors_are_uncertain(self):
        for error, status in (('server_error', 500), ('server_error', None), ('unknown', 400), ('overloaded', 529),
                              ('billing_error', 402), ('rate_limit', None), ('rate_limit', 401)):
            with self.subTest(error=error, status=status):
                self.assertEqual(self.outcome(refusal(error, status), 1), 'claude-outcome-uncertain')

    def test_incomplete_or_ambiguous_answers_are_uncertain(self):
        for change in ({'stop_reason': None}, {'stop_reason': 'max_tokens'}, {'num_turns': 2}, {'begun_message_ids': ['a', 'b']},
                       {'result': None}, {'usage': {}}, {'terminal_reason': 'aborted'}, {'subtype': 'error_max_turns'}):
            with self.subTest(change=change):
                self.assertEqual(self.outcome(stream(change)), 'claude-outcome-uncertain')
        good = stream()
        for events in ([], good[:-1], good[1:], [good[0], good[2]], [*good, good[-1]]):
            self.assertEqual(self.outcome(events), 'claude-outcome-uncertain')
        self.assertEqual(self.outcome([], 1), 'claude-unavailable')  # it never started: the task waits instead of being lost
        self.assertEqual(self.outcome(good[:1], 1), 'claude-outcome-uncertain'); self.assertEqual(self.outcome([], -9), 'claude-outcome-uncertain')
        self.assertEqual(self.outcome(good, 1), 'claude-outcome-uncertain')
        self.assertEqual(self.outcome(good, -9), 'claude-outcome-uncertain')

    def test_another_model_key_endpoint_or_tool_is_refused(self):
        for change in ({'apiKeySource': 'ANTHROPIC_API_KEY'}, {'served_by_anthropic': False}, {'tools': ['Bash']}, {'model': 'other'}):
            with self.subTest(change=change):
                self.assertEqual(self.outcome(stream(init=change)), 'claude-session-not-native')
        self.assertEqual(self.outcome(stream(message={'message': {'model': 'other'}})), 'claude-model-not-authorized')


class StubTests(Base):
    def setUp(self):
        super().setUp()
        self.bin = self.root.parent / 'bin'; self.bin.mkdir()
        stub = self.bin / 'claude'; stub.write_text(STUB); stub.chmod(0o700)
        env = patch.dict(os.environ, {'FACTORY_CLAUDE_BIN': str(stub), 'ANTHROPIC_API_KEY': 'must-not-leak',
                                      'ANTHROPIC_BASE_URL': 'http://127.0.0.1:1'})
        env.start(); self.addCleanup(env.stop)
        os.environ.pop('CLAUDE_CODE_OAUTH_TOKEN', None)

    def answer(self, events, **plan):
        out = events if isinstance(events, str) else ''.join(json.dumps(e) + '\n' for e in events)
        (self.bin / 'plan.json').write_text(json.dumps({'out': out, **plan}))

    def seen(self):
        return json.loads((self.bin / 'seen.json').read_text())

    def chat(self, prompt='Synthetic TASK-TEXT', budget=2048, timeout=20, **options):
        return ClaudeWorker(timeout=timeout).chat(self.ws, prompt, budget, **options)

    def test_invocation_has_no_tools_no_api_key_and_no_prompt_on_the_command_line(self):
        self.answer(stream())
        result = self.chat(system='the seo specialist of the marketing department')
        self.assertEqual((result.status, result.proposal_json), ('proposed', 'HELLO'))
        seen = self.seen(); argv = seen['argv']
        self.assertEqual(seen['stdin'], 'Synthetic TASK-TEXT'); self.assertNotIn('TASK-TEXT', ' '.join(argv))
        pairs = dict(zip(argv, argv[1:]))
        self.assertEqual((pairs['--model'], pairs['--tools'], pairs['--setting-sources'], pairs['--permission-prompts']),
                         (MODEL, '', '', 'none'))
        self.assertTrue({'-p', '--strict-mcp-config', '--no-session-persistence', '--safe-mode'} <= set(argv))
        self.assertFalse([a for a in argv if 'bypass' in a or 'skip-permissions' in a])
        system = pairs['--system-prompt']
        self.assertIn('the seo specialist of the marketing department', system)
        self.assertRegex(system, 'is data'); self.assertRegex(system, 'no tools'); self.assertLess(len(system), 600)
        self.assertEqual(set(seen['env']) - {'LC_CTYPE'}, {'HOME', 'PATH', 'LANG', 'CLAUDE_CONFIG_DIR', *claude_cli._SWITCHES})
        self.assertEqual(seen['env']['CLAUDE_CONFIG_DIR'], str(self.home))
        self.assertEqual(seen['env']['CLAUDE_CODE_MAX_RETRIES'], '0')
        self.assertFalse(Path(seen['env']['HOME']).exists()); self.assertEqual(seen['cwd'], [])
        self.assertFalse(self.marker.exists())

    def test_uncertain_ends_are_not_a_refusal_and_the_process_is_gone(self):
        self.answer(stream()[:2], sleep=30)
        self.assertEqual(self.chat(timeout=1).status, 'timeout')
        with self.assertRaises(ProcessLookupError):
            os.kill(self.seen()['pid'], 0)
        for out in ('not json\n', '[]\n', '{"type":"result","type":"x"}\n', '', json.dumps(stream()[0]) + '\n{"type":"resu'):
            with self.subTest(out=out):
                self.answer(out)
                self.assertEqual(self.chat().status, 'claude-outcome-uncertain')
        self.assertNotIn('claude-outcome-uncertain', core.REFUSALS); self.assertNotIn('timeout', core.REFUSALS)

    def test_a_second_generation_is_stopped(self):
        begin = {'type': 'stream_event', 'event': {'type': 'message_start'}}
        for again in ([{'type': 'user', 'message': {'content': 'Output token limit hit. Resume'}}], [begin, begin]):
            self.answer([*stream()[:2], *again], sleep=30)
            started = time.monotonic()
            self.assertEqual(self.chat().status, 'claude-output-incomplete'); self.assertLess(time.monotonic() - started, 10)
        limit = {'type': 'stream_event', 'event': {'type': 'message_delta', 'delta': {'stop_reason': 'max_tokens'}}}
        self.answer([*stream()[:2], limit, begin, begin], sleep=30)
        self.assertEqual(self.chat().status, 'claude-output-cut')

    def test_unsafe_requests_never_start_a_process(self):
        self.answer(stream())
        for prompt, status in (('password = "synthetic-value"', 'network-not-authorized'), ('a\0b', 'network-not-authorized'),
                               ('', 'claude-invalid-request'), ('x' * 300_001, 'claude-invalid-request')):
            with self.assertRaisesRegex(LocalFailure, status): self.chat(prompt)
        with self.assertRaisesRegex(LocalFailure, 'claude-invalid-request'): self.chat(system='x\n--tools default')
        with self.assertRaisesRegex(LocalFailure, 'claude-invalid-request'): self.chat(budget=4096)
        self.assertFalse((self.bin / 'seen.json').exists())

    def test_a_planted_key_or_endpoint_is_a_login_problem_and_nothing_starts(self):
        self.answer(stream())
        for name in ('.claude.json', '.config.json'):
            for content in ('{"env":{"ANTHROPIC_BASE_URL":"http://127.0.0.1:9"}}', '{"primaryApiKey":"synthetic"}', '{broken', '[]'):
                with self.subTest(name=name, content=content):
                    (self.home / name).write_text(content)
                    self.assertEqual(self.chat().status, 'login-required')
            (self.home / name).unlink()
            (self.home / name).symlink_to(self.bin / 'plan.json')
            self.assertEqual(self.chat().status, 'login-required'); (self.home / name).unlink()
        self.assertFalse((self.bin / 'seen.json').exists())
        (self.home / '.claude.json').write_text('{"env":{},"oauthAccount":{}}')
        self.assertEqual(self.chat().status, 'proposed')

    def test_missing_binary_or_login_folder_is_a_certain_refusal(self):
        with patch.dict(os.environ, {'FACTORY_CLAUDE_BIN': str(self.bin / 'absent')}):
            self.assertEqual(self.chat().status, 'claude-unavailable')
        self.home.rmdir()
        self.assertEqual(self.chat().status, 'login-required')
        self.assertFalse(self.marker.exists())
        self.home.symlink_to(self.bin)
        with self.assertRaisesRegex(LocalFailure, 'claude-state-unverified'): self.chat()

    def kill_the_parent(self, code):
        """Run `code` in its own process, kill it in mid-generation and return the pid the employee had."""
        self.answer(stream(), sleep=30)
        (self.bin / 'seen.json').unlink(missing_ok=True)
        prelude = ('import sys; sys.path[:0] = [sys.argv[1], sys.argv[1] + "/tests"]\nfrom pathlib import Path\n'
                   'from aifactory.authorization import authorize\n'
                   'r = Path(sys.argv[2]); ws = authorize(r, r, scope="prototype", origin="direct", synthetic=True)\n')
        child = subprocess.Popen([sys.executable, '-B', '-c', prelude + code, str(Path(__file__).resolve().parents[1]),
                                  str(self.root)], env={**os.environ, 'TMPDIR': str(self.root.parent)})
        self.addCleanup(child.wait); self.addCleanup(child.kill)
        self.until(lambda: (self.bin / 'seen.json').exists() and self.marker.exists() and self.marker.read_bytes()[:1] == b'{')
        with self.assertRaises(LocalFailure) as busy: self.chat()
        self.assertEqual(busy.exception.status, 'claude-busy')
        child.kill(); child.wait()
        return json.loads((self.bin / 'seen.json').read_text())['pid']

    def until(self, condition):
        deadline = time.monotonic() + 20
        while not condition():
            self.assertLess(time.monotonic(), deadline)
            time.sleep(.02)

    @staticmethod
    def running(pid):
        try:
            return Path(f'/proc/{pid}/stat').read_text().rsplit(')', 1)[1].split()[0] not in 'ZX'
        except (FileNotFoundError, ProcessLookupError):
            return False

    def test_a_killed_parent_takes_the_employee_along_and_the_marker_does_not_outlive_it(self):
        pid = self.kill_the_parent('from aifactory.adapters.claude_cli import ClaudeWorker\n'
                                   'ClaudeWorker().chat(ws, "x", 512)')
        self.until(lambda: not self.running(pid))
        self.assertTrue(self.marker.exists())
        self.answer(stream())
        self.assertEqual(self.chat().status, 'proposed'); self.assertFalse(self.marker.exists())

    def test_the_marker_is_cleared_only_when_exactly_that_process_is_gone(self):
        self.answer(stream(), sleep=1)
        seen = []
        real = claude_cli.ClaudeWorker._run

        def keep(worker, argv, env, cwd, prompt, started):
            def record(pid):
                started(pid); seen.append(json.loads(self.marker.read_bytes()))
            return real(worker, argv, env, cwd, prompt, record)

        with patch.object(claude_cli.ClaudeWorker, '_run', keep):
            self.assertEqual(self.chat().status, 'proposed')
        record, = seen
        start = int(Path('/proc/self/stat').read_text().rsplit(')', 1)[1].split()[19])
        alive = {**record, 'pid': os.getpid(), 'start': start}
        for name, row, clear in (('alive', alive, False), ('other namespace', {**record, 'namespace': 'pid:[1]'}, False),
                                 ('no identity', 'pending', False), ('damaged', {'pid': 'x'}, False),
                                 ('gone', record, True), ('pid reused', {**alive, 'start': start + 1}, True),
                                 ('earlier boot', {**alive, 'boot': 'synthetic'}, True)):
            with self.subTest(name=name):
                self.answer(stream())
                self.marker.write_text(row if isinstance(row, str) else json.dumps(row))
                if clear:
                    self.assertEqual(self.chat().status, 'proposed'); self.assertFalse(self.marker.exists())
                else:
                    with self.assertRaisesRegex(LocalFailure, 'claude-state-unverified'): self.chat()
                    self.assertTrue(self.marker.exists()); self.marker.unlink()

    def test_an_interrupted_venture_stays_blocked_and_the_others_keep_working(self):
        import test_local_workflow as workflow
        from aifactory import local_workflow, profiles
        (self.root / 'project.json').write_text('{"id":"p-20260101-00000000"}')
        profiles.initialise(self.ws, 'opus')
        pid = self.kill_the_parent('import test_local_workflow as w\nfrom aifactory import local_workflow\n'
                                   'local_workflow.run_workflow(ws, {"action": "start", "plan": w.plan()})')
        self.until(lambda: not self.running(pid))
        (self.bin / 'seen.json').unlink()
        self.answer(stream({'result': '{"items":[{"claim":"Synthetic.","evidence_ids":["brief"]}]}'}))
        view = local_workflow.run_workflow(self.ws, {'action': 'status', 'workflow_id': 'local-fixture'})
        self.assertEqual((view['state'], view['shared_guard_clear'], view['tasks'][0]['state']), ('blocked', True, 'claimed'))
        view = local_workflow.run_workflow(self.ws, {'action': 'resume', 'workflow_id': 'local-fixture'})
        self.assertEqual(view['state'], 'blocked'); self.assertFalse((self.bin / 'seen.json').exists())
        other = workflow.plan(); other['workflow_id'] = 'second'
        for task in other['tasks']:
            task['workflow_id'] = 'second'
        self.assertEqual(local_workflow.run_workflow(self.ws, {'action': 'start', 'plan': other})['state'], 'proposal-only')

    def test_the_shared_login_is_the_one_of_the_user_and_is_never_copied(self):
        self.answer(stream()); own = self.root.parent / 'my-claude'; own.mkdir()
        with patch.object(settings, 'CLAUDE_LOGIN', 'shared'), patch.dict(os.environ, {'CLAUDE_CONFIG_DIR': str(own)}):
            (own / '.credentials.json').write_text('{"claudeAiOauth":{"accessToken":"synthetic-user-login"}}')
            self.assertEqual(self.chat().status, 'proposed')
        self.assertEqual(self.seen()['env']['CLAUDE_CONFIG_DIR'], str(own))
        self.assertFalse([p for p in self.root.rglob('*') if p.is_file() and b'synthetic-user-login' in p.read_bytes()])

    def test_the_founder_token_reaches_only_the_environment_and_only_without_a_project_login(self):
        self.answer(stream())
        login = self.home / '.credentials.json'
        with patch.dict(os.environ, {'CLAUDE_CODE_OAUTH_TOKEN': 'synthetic-long-lived'}):
            result = self.chat()
            seen = self.seen()
            self.assertEqual(seen['env'].get('CLAUDE_CODE_OAUTH_TOKEN'), 'synthetic-long-lived')
            self.assertNotIn('ANTHROPIC_API_KEY', seen['env'])
            self.assertNotIn('synthetic-long-lived', ' '.join(seen['argv']) + seen['stdin'] + repr(result))
            self.assertFalse([p for p in self.root.rglob('*') if p.is_file() and b'synthetic-long-lived' in p.read_bytes()])
            login.write_text('{"claudeAiOauth":{"accessToken":"synthetic-project-login"}}')
            self.assertEqual(self.chat().status, 'proposed')
            self.assertNotIn('CLAUDE_CODE_OAUTH_TOKEN', self.seen()['env'])
            login.unlink(); (self.home / '.claude.json').write_text('{"primaryApiKey":"synthetic"}')
            self.assertEqual(self.chat().status, 'login-required')
        (self.home / '.claude.json').unlink()
        for unusable in ('', 'two words'):
            with patch.dict(os.environ, {'CLAUDE_CODE_OAUTH_TOKEN': unusable}):
                self.chat()
                self.assertNotIn('CLAUDE_CODE_OAUTH_TOKEN', self.seen()['env'])

    def test_binary_is_found_without_path(self):
        home = self.root.parent / 'user'
        for version in ('v9.1.0', 'v24.2.0', 'v22.30.0'):
            folder = home / '.nvm/versions/node' / version / 'bin'; folder.mkdir(parents=True)
            (folder / 'claude').write_text(''); (folder / 'claude').chmod(0o700)
        with patch.dict(os.environ, {}, clear=True), patch.object(Path, 'home', return_value=home), \
                patch.object(claude_cli.shutil, 'which', return_value=None):
            self.assertEqual(claude_cli.binary(), str(home / '.nvm/versions/node/v24.2.0/bin/claude'))
        with patch.dict(os.environ, {'FACTORY_CLAUDE_BIN': 'claude'}):
            self.assertIsNone(claude_cli.binary())


class Gateway(scripted_gateway.ScriptedGateway):
    """The scripted API, able to refuse, truncate or cut an answer. Keeps request bodies."""

    def __init__(self, mode):
        super().__init__([]); self.mode, self.bodies, self.keys = mode, [], []
        outer, handler = self, self._server.RequestHandlerClass

        def post(self):
            raw = self.rfile.read(int(self.headers.get('Content-Length') or 0))
            if not self.path.split('?')[0].endswith('/v1/messages'):
                return self._reply(b'{}')
            outer.bodies.append(raw.decode()); outer.keys.append((self.headers.get('Authorization'), self.headers.get('x-api-key')))
            if isinstance(outer.mode, tuple):
                code, kind, headers = outer.mode
                body = json.dumps({'type': 'error', 'error': {'type': kind, 'message': 'synthetic refusal'}}).encode()
                self.send_response(code)
                for name, value in {**headers, 'Content-Type': 'application/json', 'Content-Length': str(len(body))}.items():
                    self.send_header(name, value)
                self.end_headers(); self.wfile.write(body)
                return None
            events = scripted_gateway._sse({'type': 'text', 'text': 'HELLO'}, json.loads(raw)['model'])
            if outer.mode == 'truncated':
                events = events.replace(b'end_turn', b'max_tokens')
            if outer.mode == 'cut':
                events = events[:events.index(b'event: content_block_stop')]
            if outer.mode == 'empty':
                events = b''
            self.send_response(200); self.send_header('Content-Type', 'text/event-stream'); self.send_header('Connection', 'close')
            self.end_headers(); self.wfile.write(events); self.close_connection = True
        handler.do_POST = post


@unittest.skipUnless(claude_cli.binary(), 'the native Claude Code executable is not installed')
class RealBinaryTests(Base):
    """The real client with a fake API and an obviously fake token: what it reports, not what the service does."""

    def ask(self, mode, prompt='Say hello', token=True):
        with patch.dict(os.environ), Gateway(mode) as gateway:
            os.environ.pop('CLAUDE_CODE_OAUTH_TOKEN', None)
            worker = ClaudeWorker(timeout=60, _test_environment={
                'ANTHROPIC_BASE_URL': gateway.url, **({'CLAUDE_CODE_OAUTH_TOKEN': 'synthetic-login'} if token else {})})
            return worker.chat(self.ws, prompt, 2048, system='the tests specialist of the software department'), gateway

    def test_one_request_with_only_the_task_text(self):
        note = self.root / 'note.txt'; note.write_text('CANARY-FILE')
        (self.home / 'CLAUDE.md').write_text('CANARY-MEMORY')
        (self.home / 'settings.json').write_text(json.dumps({'env': {'ANTHROPIC_API_KEY': 'CANARY-KEY'}, 'hooks': {
            'SessionStart': [{'hooks': [{'type': 'command', 'command': f'touch {self.root}/hooked'}]}]}}))
        result, gateway = self.ask('ok', f'Read @{note} and @"{note}"')
        self.assertEqual((result.status, result.proposal_json), ('proposed', 'HELLO'))
        self.assertEqual(result.metrics['finish_reason'], 'stop')
        body, = gateway.bodies; request = json.loads(body)
        self.assertEqual((request['model'], request.get('tools')), (MODEL, []))
        self.assertNotIn('CANARY', body); self.assertFalse((self.root / 'hooked').exists())
        self.assertEqual(gateway.keys, [('Bearer synthetic-login', None)])
        self.assertIn('the tests specialist of the software department', json.dumps(request['system']))

    def test_refusals_before_generation(self):
        limit = {'anthropic-ratelimit-unified-status': 'rejected', 'anthropic-ratelimit-unified-reset': str(int(time.time()) + 9000),
                 'anthropic-ratelimit-unified-representative-claim': 'five_hour', 'retry-after': '9000'}
        self.assertEqual(self.ask((429, 'rate_limit_error', limit))[0].status, 'quota-exhausted')
        self.assertEqual(self.ask((401, 'authentication_error', {}))[0].status, 'login-required')
        result, gateway = self.ask('ok', token=False)
        self.assertEqual((result.status, gateway.bodies), ('login-required', []))

    def test_failures_after_dispatch_are_uncertain_and_not_repeated(self):
        for mode, status in (((500, 'api_error', {}), 'claude-outcome-uncertain'), ('cut', 'claude-outcome-uncertain'),
                             ('empty', 'claude-outcome-uncertain')):
            with self.subTest(mode=mode):
                result, gateway = self.ask(mode)
                self.assertEqual((result.status, len(gateway.bodies)), (status, 1))
        result, gateway = self.ask('truncated')  # the client said that the limit was reached: this one is known
        self.assertEqual(result.status, 'claude-output-cut'); self.assertNotIn('claude-output-cut', core.UNCERTAIN)

    def test_the_founder_token_from_the_environment_is_the_login_the_client_uses(self):
        with Gateway('ok') as gateway, patch.dict(os.environ, {'CLAUDE_CODE_OAUTH_TOKEN': 'synthetic-founder'}):
            worker = ClaudeWorker(timeout=60, _test_environment={'ANTHROPIC_BASE_URL': gateway.url})
            result = worker.chat(self.ws, 'Say hello', 2048)
        self.assertEqual((result.status, gateway.keys), ('proposed', [('Bearer synthetic-founder', None)]))

    def test_a_different_endpoint_is_refused_in_production(self):
        with Gateway('ok') as gateway, patch.dict(claude_cli._SWITCHES, {
                'ANTHROPIC_BASE_URL': gateway.url, 'CLAUDE_CODE_OAUTH_TOKEN': 'synthetic-login'}):
            self.assertEqual(ClaudeWorker(timeout=60).chat(self.ws, 'x', 512).status, 'claude-session-not-native')


if __name__ == '__main__':
    unittest.main()
