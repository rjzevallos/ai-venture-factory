"""Server for one service made by AI Venture Factory. Python standard library only.

    python3 serve.py SERVICE.py [PAGE.html] [--port 8000] [--data service-data] [--demo]
    python3 serve.py SERVICE.py --check checks.json     repeat the steps that were played before it was delivered

Then open http://127.0.0.1:8000/?account=demo-a in your browser. It listens on this machine only.
--demo fills a new database with the fictional records of the accounts demo-a and demo-b.

SERVICE.py is generated code. It runs apart, inside Bubblewrap: without network, without your environment and without your files,
except the folder of its own data. This program only passes requests to it.

The account in X-Account stands for a real sign-in, which this sample does not have: add one before anybody else uses it.
"""

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.util
import json
import os
from pathlib import Path
import platform
import queue
import re
import resource
import select
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from urllib.parse import parse_qsl, unquote, urlsplit

ACCOUNT = re.compile(r'[a-z0-9][a-z0-9-]{0,39}\Z')
MAX_BODY, MAX_ANSWER = 1_000_000, 4_000_000
HEADERS = {'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff', 'Referrer-Policy': 'no-referrer', 'X-Frame-Options': 'DENY'}
FAILED = b'{"error": "The service failed. Nothing was saved."}'


# --- inside the isolation: the only place where the generated file is loaded -----------------------------------

def _connect(path):
    db = sqlite3.connect(path, timeout=10)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    refused = {sqlite3.SQLITE_ATTACH, sqlite3.SQLITE_DETACH}  # one service, one database
    db.set_authorizer(lambda action, *_: sqlite3.SQLITE_DENY if action in refused else sqlite3.SQLITE_OK)
    return db


def _handle(module, path, asked):
    """One request, saved whole or not at all."""
    db = _connect(path)
    try:
        status, body = module.handle(db, asked['account'], asked['method'], asked['path'], asked['data'])
        if type(status) is not int or not 200 <= status <= 499:
            raise ValueError(f'handle returned the status {status!r}')
        json.dumps(body)
        if status < 300:
            db.commit()
        return {'status': status, 'body': body}
    finally:
        db.close()  # whatever was not committed is undone


def worker(service, data):
    answers = os.fdopen(os.dup(1), 'w', encoding='utf-8')
    os.dup2(2, 1)  # whatever the service prints is not an answer
    module = None

    def why(error, where):
        place = next((f.lineno for f in reversed(traceback.extract_tb(error.__traceback__)) if f.filename == service), '?')
        return {'failed': f'{type(error).__name__}: {error} (line {place}) {where}'.replace('\n', ' ')[:500]}
    for line in sys.stdin:
        asked = json.loads(line)
        try:
            if module is None:
                fresh = not os.path.exists(data) or not os.path.getsize(data)
                spec = importlib.util.spec_from_file_location('service', service)
                loaded = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(loaded)
                db = _connect(data)
                try:
                    db.executescript(loaded.SCHEMA)
                    if asked['demo'] and fresh and hasattr(loaded, 'seed'):
                        for account in ('demo-a', 'demo-b'):
                            loaded.seed(db, account)
                    db.commit()
                finally:
                    db.close()
                module, out = loaded, {'ready': True}
            else:
                out = _handle(module, data, asked)
        except Exception as error:
            out = why(error, 'when it starts' if module is None else f'in {asked["method"]} {asked["path"]}')
        answers.write(json.dumps(out) + '\n')
        answers.flush()


# --- outside: starts it, asks it and never loads it ------------------------------------------------------------

def sandbox(service, data):
    """Complete command that runs this same file as the worker of one service."""
    python = re.search(r'python(3\.\d+)\Z', os.path.realpath('/usr/bin/python3'))
    runtime = ('/usr/bin', f'/usr/lib/{platform.machine()}-linux-gnu', f'/usr/lib/python{python[1] if python else "3"}', '/usr/lib64')
    binds = [part for path in runtime if os.path.isdir(path) for part in ('--ro-bind', path, path)]
    return ['/usr/bin/bwrap', '--unshare-all', '--unshare-user', '--disable-userns', '--die-with-parent', '--new-session', '--cap-drop', 'ALL', '--clearenv',
            '--setenv', 'HOME', '/tmp', '--setenv', 'PATH', '/usr/bin', '--setenv', 'LC_ALL', 'C.UTF-8', '--tmpfs', '/usr', *binds, '--remount-ro', '/usr',
            '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib64', '/lib64', '--proc', '/proc', '--dev', '/dev', '--size', '67108864', '--tmpfs', '/tmp',
            '--ro-bind', str(Path(service).resolve()), '/app/service.py', '--ro-bind', str(Path(__file__).resolve()), '/app/serve.py',
            '--bind', str(Path(data).resolve()), '/data', '--remount-ro', '/', '--chdir', '/app', '--',
            '/usr/bin/python3', '-I', '-S', '-B', '/app/serve.py', '--worker', '/app/service.py', '/data/data.sqlite3']


def _limits():
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_DATA, (1 << 30, 1 << 30))
    resource.setrlimit(resource.RLIMIT_FSIZE, (256 << 20, 256 << 20))


class Service:
    """The generated service as a separate process, asked one thing at a time by one thread that owns it."""

    def __init__(self, service, data, *, demo=False, command=sandbox, seconds=10):
        self.argv, self.demo, self.seconds = command(service, data), demo, seconds
        self.child, self.errors, self.requests, self.asked = None, [], 0, queue.Queue()
        self.thread = threading.Thread(target=self._own, daemon=True)
        self.thread.start()

    def _own(self):
        while (item := self.asked.get()) is not None:
            work, reply = item
            try:
                reply.put(work())
            except Exception as error:  # whatever happens, whoever asked gets an answer and the next one too
                self._stop()
                reply.put(error)
        self._stop()

    def _do(self, work):
        reply = queue.Queue()
        self.asked.put((work, reply))
        got = reply.get()
        if isinstance(got, Exception):
            self.errors.append(f'{type(got).__name__}: {got}'[:500])
        return got

    def _stop(self):
        if self.child is not None:
            self.child.kill()
            self.child.wait()
            for pipe in (self.child.stdin, self.child.stdout):
                pipe.close()
            self.child = None

    def _say(self, message):
        """The answer of the process, or None when it died, took too long or wrote something else."""
        try:
            self.child.stdin.write(json.dumps(message).encode() + b'\n')
            self.child.stdin.flush()
        except OSError:
            return None
        raw, until = b'', time.monotonic() + self.seconds
        while not raw.endswith(b'\n'):
            if len(raw) > MAX_ANSWER or not select.select([self.child.stdout], [], [], max(0, until - time.monotonic()))[0]:
                return None
            part = os.read(self.child.stdout.fileno(), 65_536)
            if not part:
                return None
            raw += part
        try:
            answer = json.loads(raw)
        except (ValueError, RecursionError):
            return None
        return answer if isinstance(answer, dict) else None

    def _start(self):
        if self.child is not None:
            return ''
        self.child = subprocess.Popen(self.argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, cwd='/', env={'PATH': '/usr/bin'},
                                      preexec_fn=_limits)
        answer = self._say({'demo': self.demo})
        if answer is not None and answer.get('ready') is True:
            return ''
        self._stop()
        return str((answer or {}).get('failed') or 'the service did not start')

    def _answer(self, account, method, path, data):
        problem = self._start()
        answer = {'failed': problem} if problem else self._say({'account': account, 'method': method, 'path': path, 'data': data})
        if answer is None:
            self._stop()
            answer = {'failed': f'no answer in {self.seconds} s, or the process ended, in {method} {path}'}
        status = answer.get('status')
        if type(status) is int and 200 <= status <= 499:
            return status, json.dumps(answer.get('body')).encode()  # plain ASCII: a lone surrogate from a visitor cannot break it
        self.errors.append(str(answer.get('failed'))[:500])
        return 500, FAILED

    def start(self):
        """'' or why it cannot start."""
        got = self._do(self._start)
        return got if isinstance(got, str) else f'{type(got).__name__}: {got}'

    def answer(self, account, method, path, data):
        got = self._do(lambda: self._answer(account, method, path, data))
        return got if isinstance(got, tuple) else (500, FAILED)

    def restart(self):
        got = self._do(lambda: (self._stop(), self._start())[1])
        return got if isinstance(got, str) else f'{type(got).__name__}: {got}'

    def close(self):
        self.asked.put(None)
        self.thread.join(20)


# --- the page and its requests -----------------------------------------------------------------------------------

def handler(answer, page):
    class Handler(BaseHTTPRequestHandler):
        server_version, sys_version, timeout = 'factory', '', 30

        def reply(self, status, raw, kind='application/json; charset=utf-8'):
            self.send_response(status)
            for name, value in {**HEADERS, 'Content-Type': kind, 'Content-Length': str(len(raw))}.items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(raw)

        def serve(self):
            if (self.headers.get('Host') or '').rsplit(':', 1)[0] not in ('127.0.0.1', 'localhost'):  # another site cannot reach it by a name
                return self.reply(403, b'{"error": "Open it as http://127.0.0.1"}')
            address = urlsplit(self.path)
            if not address.path.startswith('/api/'):
                if self.command == 'GET' and address.path == '/' and page is not None:
                    return self.reply(200, page.read_bytes(), 'text/html; charset=utf-8')
                return self.reply(404, b'{"error": "Not found"}')
            account = self.headers.get('X-Account') or ''
            if not ACCOUNT.fullmatch(account):  # a header that other sites cannot send without permission
                return self.reply(401, b'{"error": "Say which account this is"}')
            try:
                size = int(self.headers.get('Content-Length') or 0)
                if not 0 <= size <= MAX_BODY:
                    return self.reply(413, b'{"error": "Too large"}')
                sent = json.loads(self.rfile.read(size) or b'{}')
                sent = {} if sent is None else sent  # `null` is how many pages say that there is nothing to send
                if not isinstance(sent, dict):
                    raise ValueError
            except (ValueError, RecursionError):
                return self.reply(400, b'{"error": "Send a JSON object"}')
            self.reply(*answer(account, self.command, unquote(address.path), {**dict(parse_qsl(address.query)), **sent}))

        do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = serve

        def log_message(self, *_):
            pass
    return Handler


def listen(service, folder):
    """Let a program of another isolation ask this service through a socket file, and nothing else."""
    path = Path(folder) / 'service.sock'
    door = socket.socket(socket.AF_UNIX)
    door.bind(str(path))
    door.listen(8)

    def loop():
        while True:
            try:
                link, _ = door.accept()
            except OSError:
                return
            with link, link.makefile('rwb') as lines:
                link.settimeout(30)
                try:
                    asked = json.loads(lines.readline(MAX_BODY * 2))
                    service.requests += 1  # by the page: whoever checks it sees if it uses its service at all
                    status, raw = service.answer(*(asked[k] for k in ('account', 'method', 'path', 'data')))
                    lines.write(json.dumps({'status': status, 'body': raw.decode()}).encode() + b'\n')
                except (OSError, ValueError, KeyError, TypeError, RecursionError):
                    pass
    threading.Thread(target=loop, daemon=True).start()
    return door


def remote(path):
    def answer(account, method, address, data):
        try:
            with socket.socket(socket.AF_UNIX) as link:
                link.settimeout(30)
                link.connect(path)
                with link.makefile('rwb') as lines:
                    lines.write(json.dumps({'account': account, 'method': method, 'path': address, 'data': data}).encode() + b'\n')
                    lines.flush()
                    got = json.loads(lines.readline(MAX_ANSWER))
                    return got['status'], got['body'].encode()
        except (OSError, ValueError, KeyError, TypeError, RecursionError):
            return 500, FAILED
    return answer


def ask(service, step, last):
    """One declared request. The answer is judged here, outside the isolation, so the service cannot write its own verdict."""
    account, (method, path) = step.get('account', 'one'), step['request'].split(' ', 1)
    if '{id}' in path and last is None:
        return {'id': step['id'], 'passed': False, 'detail': 'no earlier answer 201 had an id'}, None
    address = urlsplit(path.replace('{id}', str(last)))
    status, raw = service.answer(account, method, unquote(address.path), {**dict(parse_qsl(address.query)), **step.get('send', {})})
    body = json.loads(raw)
    plain = json.dumps(body, ensure_ascii=False)
    refused = 400 <= status < 500 and not (isinstance(body, dict) and body.get('error'))
    wrong = [text for text, bad in ((f'expected the status {step["status"]}', status != step['status']), (f'"{step.get("has")}" is not in it', step.get('has', '') not in plain),
                                    (f'"{step.get("lacks")}" is in it', 'lacks' in step and step['lacks'] in plain), ('a refusal needs an "error" text for the user', refused)) if bad]
    return ({'id': step['id'], 'passed': not wrong, 'detail': f'{account}: {step["request"]} -> {status} {plain[:600]}' + (f' ({"; ".join(wrong)})' if wrong else '')},
            body.get('id') if status == 201 and isinstance(body, dict) else None)


def play(service, steps):
    """([a row for each step], why it could not go on). `id` in a path is the one of the last answer 201."""
    rows, last = [], None
    for step in steps:
        if step.get('restart'):
            problem = service.restart()
            rows.append({'id': step['id'], 'passed': not problem, 'detail': problem or 'stopped and started again with the same data'})
            if problem:
                return rows, problem
            continue
        row, made = ask(service, step, last)
        last = made if made is not None else last
        rows.append(row)
    return rows, None


def check(program, steps, command):
    """The steps with a new database that disappears at the end. 0 when every one passes."""
    with tempfile.TemporaryDirectory(prefix='service-check-') as folder:
        service = Service(program, Path(folder), command=command)
        problem = service.start()
        rows, problem = ([], problem) if problem else play(service, steps)
        service.close()
    plain = lambda text: ''.join(c if c.isprintable() else ' ' for c in str(text))  # noqa: E731  the service writes part of it
    for row in rows:
        print(f'{"passed" if row["passed"] else "FAILED"}  {plain(row["id"])}: {plain(row["detail"])}')
    for text in filter(None, [problem, *service.errors]):
        print(f'ERROR  {plain(text)}')
    good = sum(row['passed'] for row in rows)
    print(f'{good} of {len(steps)} steps passed')
    return 0 if good == len(steps) and steps and not problem and not service.errors else 1


def main():
    if sys.argv[1:2] == ['--worker']:
        return worker(*sys.argv[2:4])
    if sys.argv[1:2] == ['--relay']:  # --relay SOCKET PAGE PORT, for the check of a page inside its own isolation
        return ThreadingHTTPServer(('127.0.0.1', int(sys.argv[4])), handler(remote(sys.argv[2]), Path(sys.argv[3]))).serve_forever()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('service', type=Path)
    parser.add_argument('page', type=Path, nargs='?')
    parser.add_argument('--port', type=int, default=8000)
    parser.add_argument('--data', type=Path, default=Path('service-data'), help='folder of the database (default: service-data)')
    parser.add_argument('--demo', action='store_true')
    parser.add_argument('--check', type=Path, metavar='FILE', help='play the steps of this file with a database of its own, and stop')
    parser.add_argument('--without-isolation', action='store_true', help='run the generated code with YOUR user and access to your files: read it first')
    opts = parser.parse_args()
    for path in filter(None, (opts.service, opts.page, opts.check)):
        if not path.is_file():
            parser.error(f'there is no file {path}')
    plain = lambda service, data: [sys.executable, '-I', '-S', '-B', str(Path(__file__).resolve()), '--worker', str(service.resolve()), str(data.resolve() / 'data.sqlite3')]  # noqa: E731
    if not opts.without_isolation and not os.path.exists('/usr/bin/bwrap'):
        sys.exit('This service is generated code and Bubblewrap, which keeps it apart from your files, is not installed.\nInstall it (sudo apt install bubblewrap), or read '
                 f'{opts.service} and add --without-isolation if you accept that it runs with your user.')
    if opts.check:
        return check(opts.service, json.loads(opts.check.read_text(encoding='utf-8')), plain if opts.without_isolation else sandbox)
    opts.data.mkdir(mode=0o700, exist_ok=True)
    service = Service(opts.service, opts.data, demo=opts.demo, command=plain if opts.without_isolation else sandbox)
    problem = service.start()
    if problem:
        sys.exit(f'{opts.service} did not start: {problem}')
    server = ThreadingHTTPServer(('127.0.0.1', opts.port), handler(service.answer, opts.page))
    if opts.without_isolation:
        print('WARNING: the generated code is running with your user and can reach your files.', file=sys.stderr)
    print(f'http://127.0.0.1:{server.server_port}/?account=demo-a', flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        service.close()


if __name__ == '__main__':
    sys.exit(main())
