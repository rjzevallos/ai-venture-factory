"""Providers against a real local HTTP server that plays the API: no external network, no real key."""
import io
import json
import os
from pathlib import Path
import socket
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
import unittest
from unittest.mock import patch

from aifactory import consult, deliverables, profiles, projects, providers, settings
from aifactory.core import LocalFailure

KEY = 'synthetic-value-for-tests'
PNG = b'\x89PNG\r\n\x1a\n' + b'0' * 40


class Api:
    def __init__(self):
        self.seen, self.reply, self.delay = [], None, 0
        api = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                api.seen.append({'path': self.path, 'headers': {k.lower(): v for k, v in self.headers.items()}, 'body': body})
                time.sleep(api.delay)
                status, data = api.reply
                raw = data if isinstance(data, bytes) else json.dumps(data).encode()
                try:
                    self.send_response(status); self.send_header('Content-Length', str(len(raw))); self.end_headers(); self.wfile.write(raw)
                except OSError:
                    pass

            def log_message(self, *_):
                pass
        self.server = HTTPServer(('127.0.0.1', 0), Handler)
        self.url = f'http://127.0.0.1:{self.server.server_port}'
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown(); self.server.server_close()


def chat(text='Ready.', finish='stop', **usage):
    return 200, {'choices': [{'message': {'role': 'assistant', 'content': text}, 'finish_reason': finish}],
                 'usage': {'prompt_tokens': 11, 'completion_tokens': 4, **usage}}


def message(text='Ready.', stop='end_turn'):
    return 200, {'content': [{'type': 'thinking', 'thinking': 'private'}, {'type': 'text', 'text': text}], 'stop_reason': stop,
                 'usage': {'input_tokens': 9, 'cache_read_input_tokens': 2, 'output_tokens': 5}}


class ProviderCase(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(); self.addCleanup(scratch.cleanup)
        self.master = Path(scratch.name).resolve() / 'ai-venture-factory'; self.master.mkdir()
        self.api = Api(); self.addCleanup(self.api.close)
        self.configure({'cloud': {'type': 'openai', 'base_url': self.api.url + '/v1', 'api_key_env': 'TEST_KEY', 'shared': False},
                        'claude-api': {'type': 'anthropic', 'base_url': self.api.url, 'api_key_env': 'TEST_KEY', 'shared': False},
                        'desk': {'type': 'openai-compatible', 'base_url': self.api.url + '/v1', 'context': 8192, 'output': 2048},
                        'other': {'type': 'openai-compatible', 'base_url': self.api.url + '/v1', 'context': 128000}})
        for target in (patch.object(settings, 'HOME', self.master), patch.dict(os.environ, {'TEST_KEY': KEY})):
            target.start(); self.addCleanup(target.stop)
        self.project = projects.create(self.master, label='A', profile='opus'); self.ws = self.project.workspace()

    def configure(self, rows, **more):
        for name, value in {'PROVIDERS': rows, **more}.items():
            target = patch.object(settings, name, value); target.start(); self.addCleanup(target.stop)

    def chat(self, provider='cloud', model='model-1', prompt='Write a line.', **options):
        return providers.build(provider, model).chat(self.ws, prompt, 512, system='a writer', **options)


class HttpTests(ProviderCase):
    def test_each_api_gets_its_own_request_and_the_same_answer_comes_back(self):
        self.api.reply = chat()
        result = self.chat()
        self.assertEqual((result.status, result.proposal_json, result.metrics['prompt_tokens'], result.metrics['completion_tokens']), ('proposed', 'Ready.', 11, 4))
        sent = self.api.seen[-1]
        self.assertEqual((sent['path'], sent['headers']['authorization'], sent['body']['model']), ('/v1/chat/completions', f'Bearer {KEY}', 'model-1'))
        self.assertIn('max_completion_tokens', sent['body']); self.assertNotIn('tools', sent['body']); self.assertIn('a writer', sent['body']['messages'][0]['content'])
        self.api.reply = message()
        result = self.chat('claude-api', 'claude-opus-5-6', images=[PNG])
        sent = self.api.seen[-1]
        self.assertEqual((result.proposal_json, result.metrics['prompt_tokens'], sent['path'], sent['headers']['x-api-key']), ('Ready.', 11, '/v1/messages', KEY))
        self.assertEqual([c['type'] for c in sent['body']['messages'][0]['content']], ['text', 'image'])
        self.api.reply = chat()
        self.assertEqual(self.chat('desk', 'small').status, 'proposed')
        self.assertEqual(self.api.seen[-1]['body']['max_tokens'], 512); self.assertNotIn('authorization', self.api.seen[-1]['headers'])

    def test_a_refusal_is_certain_and_anything_else_is_not_assumed(self):
        for status, expected in ((401, 'login-required'), (402, 'quota-exhausted'), (404, 'model-unavailable'), (429, 'quota-exhausted'), (400, 'request-refused'),
                                 (529, 'provider-unavailable'), (500, 'provider-outcome-uncertain'), (504, 'provider-outcome-uncertain'), (302, 'provider-outcome-uncertain')):
            self.api.reply = (status, {'error': 'text that is never shown'})
            result = self.chat()
            self.assertEqual((result.status, result.proposal_json), (expected, None), status)
            self.assertEqual(expected in providers.REFUSALS, expected not in ('provider-outcome-uncertain',))
        for reply, expected in ((chat(finish='length'), 'local-output-truncated'), ((200, b'not json'), 'provider-outcome-uncertain'), ((200, {'choices': []}), 'invalid-output'),
                                ((200, {'choices': [{'message': {'content': 'x', 'tool_calls': [1]}, 'finish_reason': 'tool_calls'}]}), 'invalid-output')):
            self.api.reply = reply
            self.assertEqual(self.chat().status, expected)
        self.assertFalse(providers.build('cloud', 'm').marker(self.ws).exists())  # no marker is left behind

    def test_a_server_that_is_off_never_received_anything_and_a_slow_one_is_uncertain(self):
        with socket.socket() as free:
            free.bind(('127.0.0.1', 0)); port = free.getsockname()[1]
        self.configure({**settings.PROVIDERS, 'off': {'type': 'openai-compatible', 'base_url': f'http://127.0.0.1:{port}/v1'}})
        with self.assertRaisesRegex(LocalFailure, 'provider-unavailable'): self.chat('off')
        self.api.reply, self.api.delay = chat(), 1.5
        worker = providers.build('cloud', 'm'); worker.timeout = 0.4
        with self.assertRaisesRegex(LocalFailure, 'timeout'): worker.chat(self.ws, 'x', 512)
        self.assertNotIn('timeout', providers.REFUSALS)

    def test_keys_come_from_the_environment_and_never_from_a_file_or_a_record(self):
        with patch.dict(os.environ, {'TEST_KEY': ''}):
            self.assertEqual(self.chat().status, 'key-missing'); self.assertEqual(self.api.seen, [])
        for row in ({'type': 'openai', 'api_key': KEY}, {'type': 'openai', 'token': KEY}, {'type': 'openai', 'api_key_env': 'sk-something'}):
            with self.assertRaises(settings.SettingsError): settings._providers({'providers': {'x': row}})
        self.api.reply = chat('{"a": 1}')
        profiles_row = {'mine': {'director': 'claude-cli:claude-opus-5-6', 'worker': 'cloud:model-1'}}
        self.configure(settings.PROVIDERS, PROFILES=profiles_row)
        profiles.switch(self.ws, 'mine', 'test')
        consult.ask(self.ws, 'hr-skills-scout', 'test', 'hello', role='a tester')
        stored = ''.join(p.read_text(errors='replace') for p in self.project.root.rglob('*') if p.is_file())
        self.assertNotIn(KEY, stored); self.assertIn('model-1', stored)

    def test_unsafe_addresses_models_and_settings_are_refused(self):
        for row in ({'base_url': 'http://api.example.com/v1'}, {'base_url': 'https://user:pass@example.com'}, {'base_url': 'ftp://127.0.0.1'}, {}, {'base_url': 'https://x.example', 'context': 10},
                    {'base_url': 'https://x.example', 'command': 'sh'}, {'base_url': 'http://192.168.1.9/v1', 'api_key_env': 'TEST_KEY'}, {'base_url': 'http://server.local/v1', 'api_key_env': 'TEST_KEY'}):
            self.configure({'bad': {'type': 'openai-compatible', **row}})
            with self.assertRaises(providers.ProviderError, msg=row): providers.build('bad', 'm')
        for provider, model in (('nobody', 'm'), ('cloud', 'm --tools x'), ('claude-cli', '')):
            with self.assertRaises(providers.ProviderError): providers.build(provider, model)

    def test_a_small_context_keeps_the_small_limits(self):
        small, large = providers.build('desk', 'm'), providers.build('other', 'm')
        self.assertEqual((small.prompt_limit, small.file_limit), (None, 6_000)); self.assertGreaterEqual(large.prompt_limit, 100_000); self.assertEqual(large.file_limit, 40_000)
        with self.assertRaisesRegex(LocalFailure, 'decomposition'): small.chat(self.ws, 'x' * 9_000, 512)
        with self.assertRaisesRegex(LocalFailure, 'vision-unavailable'): small.chat(self.ws, 'x', 512, images=[PNG])
        with self.assertRaisesRegex(LocalFailure, 'network-not-authorized'): large.chat(self.ws, 'password = "abcdef123456"', 512)


class RoleTests(ProviderCase):
    def use(self, row, **limits):
        self.configure(settings.PROVIDERS, PROFILES={'mine': {'director': 'claude-cli:claude-opus-5-6', **row}},
                       LIMITS={'tokens_per_project': 0, 'generations_per_project': 0, 'concurrency': 0, **limits})
        if profiles.active(self.ws) != 'mine':
            profiles.switch(self.ws, 'mine', 'test')

    def test_every_role_can_have_its_own_model(self):
        self.use({'worker': 'cloud:writer', 'evaluator': 'claude-api:judge', 'head': 'other:boss'})
        self.assertEqual({r: profiles.worker(self.ws, role=r).model for r in ('worker', 'evaluator', 'head')}, {'worker': 'writer', 'evaluator': 'judge', 'head': 'boss'})
        self.use({'worker': 'cloud:writer'})
        self.assertEqual(profiles.worker(self.ws, role='evaluator').model, 'writer')  # a role left out is done by the workers
        for row in ({'worker': 'nobody:x'}, {}, {'worker': 'cloud:x', 'boss': 'cloud:x'}, {'worker': 'cloud'}, {'worker': 'cloud:x', 'director': 'cloud:x'}):
            self.configure(settings.PROVIDERS, PROFILES={'bad': {'director': 'claude-cli:m', **row}})
            with self.assertRaises(profiles.ProfileError, msg=row): profiles._catalogue()

    def test_the_fallback_answers_only_after_a_certain_refusal_and_is_named(self):
        self.use({'worker': 'cloud:writer', 'fallback': 'other:spare'})
        replies = {'writer': (429, {}), 'spare': chat('From the spare.')}
        handler = self.api.server.RequestHandlerClass.do_POST

        def by_model(request):  # the same server answers by model
            length = int(request.headers['Content-Length']); raw = request.rfile.read(length)
            request.rfile = io.BytesIO(raw); self.api.reply = replies[json.loads(raw)['model']]
            handler(request)
        with patch.object(self.api.server.RequestHandlerClass, 'do_POST', by_model):
            text, receipt = consult.ask(self.ws, 'hr-skills-scout', 'test', 'hello', role='a tester')
            self.assertEqual((text, receipt['model']), ('From the spare.', 'spare'))
            replies['writer'] = (500, {})  # it may have been generated: nobody else is asked
            with self.assertRaises(consult.ConsultError) as unknown: consult.ask(self.ws, 'hr-skills-scout', 'test', 'hello again', role='a tester')
            self.assertTrue(unknown.exception.sent); self.assertEqual(self.api.seen[-1]['body']['model'], 'writer')

    def test_nobody_stands_in_for_the_evaluator_or_a_head(self):
        self.use({'worker': 'cloud:writer', 'evaluator': 'claude-api:judge', 'head': 'other:boss', 'fallback': 'other:spare'})
        self.assertEqual({r: getattr(profiles.worker(self.ws, role=r), 'second', None) is not None for r in ('worker', 'evaluator', 'head')}, {'worker': True, 'evaluator': False, 'head': False})

    def test_a_programmer_is_optional_and_has_the_same_fallback(self):
        self.use({'worker': 'cloud:writer'})
        self.assertEqual(profiles.worker(self.ws, role='coder').model, 'writer')
        self.use({'worker': 'cloud:writer', 'coder': 'desk:programmer', 'fallback': 'cloud:writer'})
        coder, worker = profiles.worker(self.ws, role='coder'), profiles.worker(self.ws)
        self.assertEqual((coder.model, coder.second.model, worker.model, getattr(worker, 'second', None)), ('programmer', 'writer', 'writer', None))  # nobody is their own fallback
        self.assertEqual(profiles.room(self.ws), 0)  # what is planned has to fit the smaller of the two
        self.assertEqual(profiles.describe(self.ws)['coder'], {'provider': 'desk', 'model': 'programmer'})
        self.assertEqual({kind: deliverables.role({'type': kind}) for kind in ('doc/markdown', 'data/json', 'image/svg', 'web/html-app', 'service/python-app', 'code/js-tests', 'godot/script', 'cad/openscad')},
                         {'doc/markdown': 'worker', 'data/json': 'worker', 'image/svg': 'worker', 'web/html-app': 'coder', 'service/python-app': 'coder', 'code/js-tests': 'coder', 'godot/script': 'coder', 'cad/openscad': 'coder'})

    def test_a_profile_that_was_removed_is_named_and_can_be_changed(self):
        self.use({'worker': 'cloud:writer'})
        self.configure(settings.PROVIDERS, PROFILES={})
        self.assertEqual(profiles.active(self.ws), 'mine')  # listing the projects still works
        with self.assertRaisesRegex(profiles.ProfileError, 'unknown profile mine'): profiles.worker(self.ws)
        self.assertEqual(profiles.switch(self.ws, 'opus', 'the other one is gone')['active'], 'opus')

    def test_a_lost_answer_of_a_provider_is_never_asked_again_by_revising_the_plan(self):
        from aifactory import venture
        self.use({'worker': 'cloud:writer'})
        slug = venture.create(self.ws, 'A fictional tea shop for cyclists who read poetry.')['slug']
        venture.add_evidence(self.ws, slug, {'query': 'tea', 'provider': 'web', 'sources': [{'url': f'https://example.org/{n}', 'title': 'Fictional source', 'excerpt': 'A fictional excerpt about tea and bicycles that is long enough. ' * 2} for n in range(2)]})
        self.api.reply = (500, {})
        self.assertEqual(venture.run(self.ws, slug)['state'], 'blocked'); sent = len(self.api.seen)
        with self.assertRaisesRegex(venture.VentureError, 'unknown result'): venture.plan(self.ws, slug, revise=True)
        self.assertEqual(len(self.api.seen), sent)

    def test_a_project_stops_at_the_limits_of_its_owner(self):
        self.use({'worker': 'cloud:writer'}, generations_per_project=2)
        self.api.reply = chat()
        for n in range(3):
            outcome = profiles.worker(self.ws).chat(self.ws, f'line {n}', 512).status
        self.assertEqual((outcome, len(self.api.seen)), ('budget-exhausted', 2))
        self.use({'worker': 'cloud:writer'}, tokens_per_project=30)
        self.assertEqual(profiles.worker(self.ws).chat(self.ws, 'x', 512).status, 'budget-exhausted')
        (self.project.root / 'metrics/budget.json').write_text('{broken')
        with self.assertRaisesRegex(LocalFailure, 'budget-exhausted'): profiles.worker(self.ws).chat(self.ws, 'x', 512)

    def test_no_more_generations_at_once_than_allowed(self):
        self.use({'worker': 'cloud:writer'}, concurrency=1)
        other = projects.create(self.master, label='B', profile='opus').workspace()
        self.api.reply, self.api.delay = chat(), 0.3
        running, most = [], []
        real = providers.HttpWorker._post

        def spy(worker, *args):
            running.append(1); most.append(len(running))
            try: return real(worker, *args)
            finally: running.pop()
        with patch.object(providers.HttpWorker, '_post', spy):
            jobs = [threading.Thread(target=lambda ws: providers.Managed(providers.build('cloud', 'm'), None, settings.LIMITS).chat(ws, 'x', 512), args=(ws,)) for ws in (self.ws, other)]
            [j.start() for j in jobs]; [j.join() for j in jobs]
        self.assertEqual((max(most), len(most)), (1, 2))


if __name__ == '__main__':
    unittest.main()
