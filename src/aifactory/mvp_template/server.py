"""Fixed MVP host (Python-owned, not generated): serves index.html and the declared domain functions.

Only functions listed in spec.SPEC are callable; parameters are filtered and type-checked against
the spec; it binds to 127.0.0.1 only and keeps data in memory.
"""

import copy
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import domain
from spec import SPEC

_TYPES = {'str': str, 'int': int, 'float': (int, float), 'bool': bool}
STORE = copy.deepcopy(SPEC['sample_data'])
FUNCTIONS = {fn['name']: fn for fn in SPEC['functions']}
PAGE = (Path(__file__).with_name('index.html')).read_bytes()


def call(name, body):
    fn = FUNCTIONS.get(name)
    if fn is None or not isinstance(body, dict):
        return 404, {'error': 'unknown function'}
    params = {}
    for p in fn['params']:
        value = body.get(p['name'])
        if not isinstance(value, _TYPES[p['type']]) or (p['type'] != 'bool' and isinstance(value, bool)):
            return 400, {'error': f'parameter {p["name"]} must be {p["type"]}'}
        params[p['name']] = value
    try:
        result = getattr(domain, name)(copy.deepcopy(STORE), **params)
        json.dumps(result)
    except Exception as error:  # report domain failures without leaking a traceback
        return 500, {'error': type(error).__name__}
    return 200, {'result': result}


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, payload, kind='application/json'):
        data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        self.send_response(code)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'unsafe-inline' 'self'; "
                                                    "style-src 'unsafe-inline'; connect-src 'self'")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path in ('/', '/index.html'):
            return self._send(200, PAGE, 'text/html; charset=utf-8')
        return self._send(404, {'error': 'not found'})

    def do_POST(self):
        if not self.path.startswith('/api/'):
            return self._send(404, {'error': 'not found'})
        length = int(self.headers.get('Content-Length') or 0)
        if length > 16_384:
            return self._send(413, {'error': 'too large'})
        try:
            body = json.loads(self.rfile.read(length) or b'{}')
        except ValueError:
            return self._send(400, {'error': 'invalid JSON'})
        self._send(*call(self.path[len('/api/'):], body))

    def log_message(self, *args):
        pass


def serve(port=0):
    return ThreadingHTTPServer(('127.0.0.1', port), Handler)


if __name__ == '__main__':
    server = serve(8765)
    print('MVP on http://127.0.0.1:8765')
    server.serve_forever()
