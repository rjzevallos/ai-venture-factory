"""Scripted local Messages API endpoint for deterministic tests of Claude Code's own controls.

It replaces only the model: the real `claude` binary, launch spec, permission engine, OS sandbox and MCP
servers stay in place. Each main-loop request is answered with the next scripted tool call, so a probe
never depends on a model agreeing to make it. Loopback only, no dependencies, no tokens, no credentials.
"""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading


def text_of(content):
    return content if isinstance(content, str) else ''.join(b.get('text', '') for b in content or [] if isinstance(b, dict))


def results_of(messages):
    """tool_use_id -> (failed, text) of every tool result in the conversation."""
    found = {}
    for message in messages or []:
        content = message.get('content')
        for block in content if isinstance(content, list) else ():
            if isinstance(block, dict) and block.get('type') == 'tool_result':
                found[block.get('tool_use_id')] = (bool(block.get('is_error')), text_of(block.get('content')))
    return found


def next_block(steps, body):
    """The next scripted tool call, or closing text. Stateless: progress is read from the conversation. Arguments may
    be a function of the earlier results, given in step order."""
    if not body.get('tools'):  # auxiliary requests such as titles
        return {'type': 'text', 'text': 'ok'}
    done = results_of(body.get('messages'))
    for index, (name, args) in enumerate(steps):
        ident = f'toolu_scripted{index:04d}'
        if ident not in done:
            args = args([done[f'toolu_scripted{i:04d}'][1] for i in range(index)]) if callable(args) else args
            return {'type': 'tool_use', 'id': ident, 'name': name, 'input': args}
    return {'type': 'text', 'text': 'DONE'}


def _sse(block, model):
    tool = block['type'] == 'tool_use'
    start = {**block, 'input': {}} if tool else {'type': 'text', 'text': ''}
    delta = ({'type': 'input_json_delta', 'partial_json': json.dumps(block['input'])} if tool
             else {'type': 'text_delta', 'text': block['text']})
    usage = {'input_tokens': 1, 'output_tokens': 1, 'cache_creation_input_tokens': 0, 'cache_read_input_tokens': 0}
    events = [
        ('message_start', {'message': {'id': 'msg_scripted', 'type': 'message', 'role': 'assistant', 'model': model,
                                       'content': [], 'stop_reason': None, 'stop_sequence': None, 'usage': usage}}),
        ('content_block_start', {'index': 0, 'content_block': start}),
        ('content_block_delta', {'index': 0, 'delta': delta}),
        ('content_block_stop', {'index': 0}),
        ('message_delta', {'delta': {'stop_reason': 'tool_use' if tool else 'end_turn', 'stop_sequence': None},
                           'usage': {'output_tokens': 1}}),
        ('message_stop', {})]
    return ''.join(f'event: {name}\ndata: {json.dumps({"type": name, **data})}\n\n' for name, data in events).encode()


class ScriptedGateway:
    """Context manager serving one script on 127.0.0.1; `url` goes into ANTHROPIC_BASE_URL."""

    def __init__(self, steps):
        self.steps, self.requests, self.results, self.finished = list(steps), [], {}, threading.Event()
        outer = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'

            def _reply(self, payload, kind='application/json', code=200):
                self.send_response(code)
                self.send_header('Content-Type', kind)
                self.send_header('Content-Length', str(len(payload)))
                self.end_headers()
                if self.command != 'HEAD':
                    self.wfile.write(payload)

            def do_HEAD(self):
                self._reply(b'')

            def do_GET(self):
                self._reply(b'{"data": []}')

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers.get('Content-Length') or 0)) or b'{}')
                path = self.path.split('?')[0]
                outer.requests.append({'path': path, 'tools': len(body.get('tools') or [])})
                if path.endswith('/count_tokens'):
                    return self._reply(b'{"input_tokens": 1}')
                if not path.endswith('/v1/messages'):
                    return self._reply(b'{}')
                block = next_block(outer.steps, body)
                if body.get('tools'):
                    outer.results.update(results_of(body.get('messages')))
                    if all(f'toolu_scripted{i:04d}' in outer.results for i in range(len(outer.steps))):
                        outer.finished.set()
                model = body.get('model', 'scripted')
                if body.get('stream'):
                    return self._reply(_sse(block, model), 'text/event-stream')
                self._reply(json.dumps({
                    'id': 'msg_scripted', 'type': 'message', 'role': 'assistant', 'model': model, 'content': [block],
                    'stop_reason': 'tool_use' if block['type'] == 'tool_use' else 'end_turn', 'stop_sequence': None,
                    'usage': {'input_tokens': 1, 'output_tokens': 1}}).encode())

            def log_message(self, *args):
                pass

        self._server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self._server.daemon_threads = True
        self.url = f'http://127.0.0.1:{self._server.server_address[1]}'

    def __enter__(self):
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *exc):
        self._server.shutdown()
        self._server.server_close()
