import contextlib
import http.server
import importlib.util
import io
import json
from pathlib import Path
import socket
import subprocess
import sys
import threading
import unittest
from unittest.mock import patch
import urllib.request

from aifactory import providers, settings


def scripts():
    skill = settings.DATA / 'skills' / 'omniroute'
    return (skill if skill.is_dir() else settings.DATA / 'release/public/skills/omniroute') / 'scripts'


class OmniRouteReadinessTests(unittest.TestCase):
    def test_a_capture_through_a_gateway_is_accepted_only_when_nothing_was_changed(self):
        with socket.socket() as free:
            free.bind(('127.0.0.1', 0)); port = free.getsockname()[1]

        class Gateway(http.server.BaseHTTPRequestHandler):
            """Plays the part of the real gateway: passes the request on, with the headers that version 3.8.56 sends."""
            change = staticmethod(lambda text: text)
            def log_message(self, *args): pass
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                body['messages'][1]['content'] = self.change(body['messages'][1]['content'])
                with urllib.request.urlopen(f'http://127.0.0.1:{port}/v1/chat/completions', json.dumps(body).encode(), timeout=10) as reply: answer = reply.read()
                self.send_response(200)
                for k, v in {'X-OmniRoute-Version': '3.8.56', 'X-OmniRoute-Provider': 'one', 'X-OmniRoute-Model': 'm', 'X-OmniRoute-Cache-Hit': 'false',
                             'X-OmniRoute-Decision': 'strategy=single; provider=one', 'X-OmniRoute-Compression': 'off; source=off', 'Content-Length': str(len(answer))}.items(): self.send_header(k, v)
                self.end_headers(); self.wfile.write(answer)

        with http.server.ThreadingHTTPServer(('127.0.0.1', 0), Gateway) as gateway:
            threading.Thread(target=gateway.serve_forever, daemon=True).start()
            argv = [sys.executable, '-I', '-B', str(scripts() / 'capture_receipt.py'), 'one/m', '--port', str(port), '--gateway']
            for change, code in ((lambda text: text, 0), (lambda text: text.replace('KEEP-7: 1 failed', ''), 2)):
                Gateway.change = staticmethod(change)
                packet = subprocess.run([*argv, f'http://127.0.0.1:{gateway.server_port}/v1'], capture_output=True, text=True, timeout=60)
                self.assertEqual(packet.returncode, 0, packet.stderr)
                checked = subprocess.run([sys.executable, '-I', '-B', str(scripts() / 'check_receipt.py')], input=packet.stdout, capture_output=True, text=True, timeout=60)
                self.assertEqual(checked.returncode, code, checked.stderr)
            gateway.shutdown()
        spec = importlib.util.spec_from_file_location('capture_receipt', scripts() / 'capture_receipt.py')
        capture = importlib.util.module_from_spec(spec); spec.loader.exec_module(capture)
        with patch.object(capture, 'exposed', return_value='192.0.2.7'), patch.object(sys, 'argv', ['capture_receipt.py', 'one/m']), \
                contextlib.redirect_stderr(io.StringIO()) as said:
            self.assertEqual(capture.main(), 2)
        self.assertIn('OMNIROUTE_SERVER_HOST=127.0.0.1', said.getvalue())
        self.assertEqual(subprocess.run([*argv, 'http://example.org/v1'], capture_output=True, timeout=60).returncode, 2)

    def test_exact_route_and_intact_messages_are_required_before_activation(self):
        script = scripts() / 'check_receipt.py'
        self.assertNotIn('omniroute', providers.known())
        client = providers.OpenAICompatible('local-probe', {'type': 'openai-compatible', 'base_url': 'http://127.0.0.1:20128/v1'}, 'single/model')
        contract = 'Exact constraints\n- Never trim the checkpoint evidence.\n\n'
        request = client._body('Role', contract, (), 256)
        self.assertEqual(request['messages'][-1]['content'], contract)
        headers = {'X-OmniRoute-Version': '3.8.56', 'X-OmniRoute-Model': 'model', 'X-OmniRoute-Provider': 'single',
                   'X-OmniRoute-Decision': 'strategy=single; provider=single', 'X-OmniRoute-Compression': 'off; source=request',
                   'X-OmniRoute-Cache-Hit': 'false'}
        packet = {'expected_provider': 'single', 'expected_model': 'model', 'headers': headers,
                  'sent_messages': request['messages'], 'upstream_messages': request['messages']}

        def probe(row):
            return subprocess.run([sys.executable, '-I', '-B', str(script)], input=json.dumps(row), text=True, capture_output=True)

        ok = probe(packet)
        self.assertEqual(ok.returncode, 0, ok.stderr)
        self.assertEqual(json.loads(ok.stdout), {'result': 'fixture-compatible', 'provider': 'single', 'model': 'model', 'activated': False})
        for changed in ({'upstream_messages': request['messages'][:1]}, {'headers': {**headers, 'X-OmniRoute-Provider': 'other'}},
                        {'headers': {**headers, 'X-OmniRoute-Fallback-Attempts': '1'}},
                        {'headers': {**headers, 'X-OmniRoute-Account-Fallbacks': '1'}}, {'headers': {**headers, 'X-OmniRoute-Emergency-Fallback': 'true'}},
                        {'headers': {**headers, 'X-OmniRoute-Compression': 'lite'}}):
            refused = probe({**packet, **changed})
            self.assertEqual(refused.returncode, 2, refused.stderr)
            self.assertFalse(refused.stdout)
