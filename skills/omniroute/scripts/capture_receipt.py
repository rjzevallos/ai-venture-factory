"""Send one synthetic message through a local OmniRoute and print what check_receipt.py needs. No model is used.

usage: python3 capture_receipt.py PROVIDER/MODEL [--gateway http://127.0.0.1:20128/v1] [--port 9901] | python3 check_receipt.py

This script plays the part of the upstream: while it runs, the only connection of the gateway has to point to
http://127.0.0.1:PORT/v1. If the gateway asks for a key, put it in the environment variable OMNIROUTE_API_KEY.
"""
import argparse
import http.server
import json
import os
import socket
import sys
import threading
import urllib.error
import urllib.parse
import urllib.request

SENT = [{'role': 'system', 'content': 'Synthetic contract C-1: never drop the line KEEP-7.'},
        {'role': 'user', 'content': 'Test log\n' + '\n'.join(f'line {n}: ok' for n in range(60)) + '\nKEEP-7: 1 failed\n\ndef f():\n    return  1\n'}]


class Upstream(http.server.BaseHTTPRequestHandler):
    seen = []

    def log_message(self, *args):
        pass

    def answer(self, value):
        body = json.dumps(value).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.answer({'object': 'list', 'data': []})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        self.seen.append(body.get('messages'))
        self.answer({'id': 'synthetic', 'object': 'chat.completion', 'created': 1, 'model': body.get('model'),
                     'choices': [{'index': 0, 'message': {'role': 'assistant', 'content': 'recorded'}, 'finish_reason': 'stop'}],
                     'usage': {'prompt_tokens': 1, 'completion_tokens': 1, 'total_tokens': 2}})


def exposed(port):
    """The address of this machine in its network where the gateway also answers, or None. Nothing leaves the machine."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(('192.0.2.1', 9))  # a datagram socket only chooses its own address here
            address = probe.getsockname()[0]
            if address.startswith('127.'):
                return None
            socket.create_connection((address, port), timeout=2).close()
            return address
        except OSError:
            return None


def main():
    known = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    known.add_argument('model', metavar='PROVIDER/MODEL')
    known.add_argument('--gateway', default='http://127.0.0.1:20128/v1')
    known.add_argument('--port', type=int, default=9901)
    opts = known.parse_args()
    provider, _, model = opts.model.partition('/')
    gateway = urllib.parse.urlsplit(opts.gateway)
    if not model or gateway.hostname not in ('127.0.0.1', 'localhost', '::1'):
        known.error('write PROVIDER/MODEL and a gateway of this machine')
    address = exposed(gateway.port or 80)
    if address:
        print(f'Refused: the gateway also answers at {address}, so others in your network could use it. Stop it and start it again with '
              'OMNIROUTE_SERVER_HOST=127.0.0.1', file=sys.stderr)
        return 2
    key = os.environ.get('OMNIROUTE_API_KEY')
    request = urllib.request.Request(opts.gateway.rstrip('/') + '/chat/completions', json.dumps({'model': opts.model, 'messages': SENT, 'stream': False}).encode(),
                                     {'Content-Type': 'application/json', **({'Authorization': f'Bearer {key}'} if key else {})})
    try:
        with http.server.ThreadingHTTPServer(('127.0.0.1', opts.port), Upstream) as upstream:
            threading.Thread(target=upstream.serve_forever, daemon=True).start()
            try:
                with urllib.request.urlopen(request, timeout=60) as reply:
                    headers = {k: v for k, v in reply.headers.items() if k.lower().startswith('x-omniroute-')}
            finally:
                upstream.shutdown()
    except urllib.error.HTTPError as error:
        print(f'OmniRoute answered {error.code}: check the model name, the key and that its connection points to port {opts.port}', file=sys.stderr)
        return 2
    except OSError as error:
        print(f'No receipt: {error}. Is the gateway running, and is port {opts.port} free?', file=sys.stderr)
        return 2
    if len(Upstream.seen) != 1:
        print(f'{len(Upstream.seen)} requests reached this upstream instead of 1: the gateway used another route or repeated the message', file=sys.stderr)
        return 2
    print(json.dumps({'expected_provider': provider, 'expected_model': model, 'headers': headers, 'sent_messages': SENT, 'upstream_messages': Upstream.seen[0]}))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
