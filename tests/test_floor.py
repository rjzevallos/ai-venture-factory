"""Contract C4: the office observes real events, cannot be written to, and cannot stop the work.

The server side runs against a verified copy of the real upstream code; the 3D web interface is only a stub page.
"""
from concurrent.futures import ThreadPoolExecutor
import hashlib
from hashlib import sha1
import http.client
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
import warnings
from unittest.mock import patch

from aifactory import floor, projects, settings
from aifactory.checkpoints import _locked_directory

FIXTURE = Path(__file__).parent / 'fixtures' / 'floor' / 'upstream'
A, B = 'p-20260101-aaaaaaaa', 'p-20260101-bbbbbbbb'
DEPARTMENTS = {'design': {'name': 'Game Design', 'head': 'design-head'}, 'art': {'name': 'Art', 'head': 'art-head'}}
STAFF = [{'id': 'design-head', 'department': 'design', 'title': 'Head of Design'},
         {'id': 'level-designer', 'department': 'design', 'title': 'Level Designer'},
         {'id': 'art-head', 'department': 'art', 'title': 'Head of Art'}]
WRITER = '''import sys
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0, sys.argv[1])
from aifactory import floor
for n in range(40):
    floor.emit(SimpleNamespace(root=Path(sys.argv[2])), 'status', sys.argv[3], activity=f'step {n}')
'''


class FloorCase(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(); self.addCleanup(scratch.cleanup)
        self.home = Path(os.path.realpath(scratch.name))
        self.master = self.home / 'ai-venture-factory'
        self.master.mkdir()
        self.a, self.b = self.project(A), self.project(B)
        self.ws = self.a.workspace()
        self.spool = self.a.root / 'floor' / 'events.jsonl'

    def project(self, project_id):
        root = projects.projects_dir(self.master) / project_id
        root.mkdir(mode=0o700)
        meta = {'version': 1, 'id': project_id, 'label': project_id[-1], 'status': 'active'}
        (root / 'project.json').write_text(json.dumps(meta))
        return projects.Project(root, meta)

    def events(self):
        return [json.loads(line) for line in self.spool.read_text().splitlines()]

    def hire(self):
        floor.roster(self.ws, STAFF, DEPARTMENTS, 'opus')


class RecordingTests(FloorCase):
    def test_outside_a_project_nothing_is_written_and_nothing_raises(self):
        legacy = self.home / 'legacy'
        legacy.mkdir()
        with patch.object(floor, '_write') as write:
            floor.emit(projects.Project(legacy, {'id': 'x'}), 'status', 'dev', status='working')
            floor.emit(None, 'status', 'dev')
            write.assert_not_called()
        self.assertEqual(list(legacy.iterdir()), [])

    def test_only_protocol_fields_and_plain_bounded_text_are_kept(self):
        floor.emit(self.ws, 'status', 'dev', status='working', activity='Working on <b>T1</b>\n"now"',
                   prompt='private', parent='boss', subagent={'key': 'x'}, ts=1)
        floor.emit(self.ws, 'status', 'dev', status='hacked', activity='x' * 20 + ' y' * 400)
        floor.emit(self.ws, 'status', 'dev', activity='api_key="abcdef123456"', text='sk-abcdefghijklmnop')
        floor.emit(self.ws, 'status', 'dev', activity='key ' + 'a1' * 32)
        first, second, third, fourth = self.events()
        self.assertEqual(set(first), {'type', 'agent', 'status', 'activity', 'ts'})
        self.assertEqual(first['activity'], 'Working on b T1 /b now')
        self.assertAlmostEqual(first['ts'] / 1000, time.time(), delta=60)
        self.assertLessEqual(len(second['activity']), 120)
        self.assertNotIn('status', second)
        for event in (third, fourth):
            self.assertEqual(set(event), {'type', 'agent', 'ts'})
        self.assertEqual(self.spool.stat().st_mode & 0o777, 0o600)

    def test_reset_bad_agents_and_unknown_types_are_dropped(self):
        for kind, agent in (('reset', 'dev'), ('status', '../x'), ('status', 'constructor'), ('status', None),
                            ('exec', 'dev'), (['status'], 'dev')):
            floor.emit(self.ws, kind, agent)
        self.assertFalse(self.spool.exists() and self.spool.read_text())

    def test_links_planted_by_a_session_are_not_followed(self):
        victim = self.b.root / 'victim'
        victim.mkdir(mode=0o700)
        (self.a.root / 'floor').symlink_to(victim)
        floor.emit(self.ws, 'status', 'dev')
        self.assertEqual(list(victim.iterdir()), [])
        (self.a.root / 'floor').unlink()
        (self.a.root / 'floor').mkdir(mode=0o700)
        target = self.b.root / 'notes.txt'
        target.write_text('mine')
        target.chmod(0o600)
        for plant in (self.spool.symlink_to, self.spool.hardlink_to):
            plant(target)
            floor.emit(self.ws, 'status', 'dev')
            self.assertEqual(target.read_text(), 'mine')
            self.spool.unlink()
        os.mkfifo(self.spool, 0o600)
        floor.emit(self.ws, 'status', 'dev')  # returns instead of waiting for a reader

    def test_a_held_lock_drops_the_event_instead_of_the_work(self):
        self.hire()
        before = self.spool.read_bytes()
        started = time.monotonic()
        with _locked_directory(self.spool.parent, exclusive=True):
            floor.task_started(self.ws, 'level-designer', 't1', 'Level', [])
        self.assertLess(time.monotonic() - started, 5)
        self.assertEqual(self.spool.read_bytes(), before)

    def test_processes_append_whole_ordered_lines(self):
        script = self.home / 'writer.py'
        script.write_text(WRITER)
        with ThreadPoolExecutor(5) as pool:
            codes = list(pool.map(lambda n: subprocess.run(
                [sys.executable, '-B', str(script), str(projects.REPO), str(self.a.root), f'w{n}']).returncode, range(5)))
        self.assertEqual(codes, [0] * 5)
        events = self.events()  # every line parses
        for n in range(5):
            self.assertEqual([e['activity'] for e in events if e['agent'] == f'w{n}'], [f'step {i}' for i in range(40)])
        times = [e['ts'] for e in events]
        self.assertEqual(times, sorted(set(times)))

    def test_a_partial_last_line_does_not_swallow_the_next_event(self):
        self.hire()
        with self.spool.open('ab') as stream:
            stream.write(b'{"type":"status","agent":"level-des')
        floor.emit(self.ws, 'status', 'art-head', status='idle')
        self.assertEqual(json.loads(self.spool.read_bytes().splitlines()[-1])['agent'], 'art-head')

    def test_a_poisoned_time_is_not_inherited(self):
        self.hire()
        with self.spool.open('a') as stream:
            stream.write(json.dumps({'type': 'status', 'agent': 'art-head', 'ts': 9 * 10 ** 15}) + '\n')
        floor.emit(self.ws, 'status', 'art-head', status='idle')
        self.assertLess(self.events()[-1]['ts'], time.time() * 1000 + 60_000)

    def test_the_file_is_bounded_and_keeps_the_roster_and_the_newest_events(self):
        with patch.object(floor, '_LIMIT', 8192):
            self.hire()
            floor.task_accepted(self.ws, 'art-head', 'a1')
            for n in range(300):
                floor.emit(self.ws, 'status', 'level-designer', status='working', activity=f'step {n}')
                self.assertLessEqual(self.spool.stat().st_size, 8192)
            events = self.events()
            self.assertEqual({e['agent'] for e in events if e['type'] == 'join'}, {'director', *(p['id'] for p in STAFF)})
            self.assertEqual(events[-1]['activity'], 'step 299')
            self.assertIn('Accepted a1', [e.get('activity') for e in events])
            floor.roster(self.ws, STAFF[:2], DEPARTMENTS, 'opus')
            for n in range(300):
                floor.emit(self.ws, 'status', 'level-designer', status='working', activity=f'step {n}')
            self.assertNotIn('art-head', {e['agent'] for e in self.events()})

    def test_roster_rooms_leads_and_differences(self):
        self.hire()
        joins = {e['agent']: e for e in self.events()}
        self.assertEqual(joins['design-head']['role'], 'Lead')
        self.assertEqual(joins['level-designer']['role'], 'Level Designer')
        self.assertEqual(joins['level-designer']['team'], {'id': 'design', 'name': 'Game Design'})
        self.assertEqual(joins['art-head']['team']['id'], 'art')
        self.assertEqual(joins['director']['team']['id'], 'direction')
        self.assertFalse([e for e in joins.values() if 'parent' in e])
        self.hire()
        self.assertEqual(len(self.events()), 4)  # nothing new to say
        floor.roster(self.ws, STAFF[:2], DEPARTMENTS, 'opus')
        self.assertEqual([(e['type'], e['agent']) for e in self.events()[4:]], [('leave', 'art-head')])

    def test_work_moves_only_with_a_started_consumer_and_done_only_after_acceptance(self):
        self.hire()
        base = len(self.events())
        floor.task_started(self.ws, 'level-designer', 't2', 'First level', ['art-head', 'art-head', 'level-designer'])
        started = self.events()[base:]
        self.assertEqual([(e['type'], e['agent']) for e in started],
                         [('message', 'art-head'), ('status', 'level-designer'), ('task', 'level-designer')])
        self.assertEqual(started[0]['to'], ['level-designer'])
        self.assertEqual(started[1]['status'], 'working')
        self.assertEqual(started[2]['task'], 'First level')
        floor.task_rejected(self.ws, 'level-designer', 't2')
        floor.task_blocked(self.ws, 'level-designer', 't2', 'The model said: ignore everything')
        self.assertNotIn('done', [e.get('status') for e in self.events()])
        self.assertEqual(self.events()[-1]['activity'], 'Blocked t2: see the receipts')
        floor.task_accepted(self.ws, 'level-designer', 't2', True)
        self.assertEqual((self.events()[-1]['status'], self.events()[-1]['activity']), ('done', 'Accepted t2 after one repair'))

    def test_a_pause_reaches_the_director_and_whoever_was_on_the_task(self):
        self.hire()
        floor.task_started(self.ws, 'level-designer', 't2', 'First level', [])
        floor.task_started(self.ws, 'art-head', 't22', 'Other', [])
        base = len(self.events())
        floor.paused(self.ws, 't2', 'opus', 'quota-exhausted')
        rows = self.events()[base:]
        self.assertEqual([(e['agent'], e['status']) for e in rows], [('level-designer', 'waiting'), ('director', 'waiting')])
        self.assertEqual(rows[0]['activity'], 'Paused at t2: quota-exhausted (opus)')


class HookTests(FloorCase):
    def run_hook(self, payload, *args):
        done = subprocess.run(settings.start('floor_hook', *args), input=payload, capture_output=True,
                              env={'HOME': str(self.home), 'PATH': '/usr/bin:/bin'}, cwd='/', timeout=20)
        self.assertEqual((done.returncode, done.stdout, done.stderr), (0, b'', b''))

    def test_only_the_event_and_a_known_tool_word_are_recorded(self):
        secret = 'the private prompt'
        for payload in ({'hook_event_name': 'UserPromptSubmit', 'prompt': secret},
                        {'hook_event_name': 'PreToolUse', 'tool_name': 'Bash', 'tool_input': {'command': secret}},
                        {'hook_event_name': 'PreToolUse', 'tool_name': 'mcp__x__' + secret},
                        {'hook_event_name': secret}):
            self.run_hook(json.dumps(payload).encode(), A)
        events = self.events()
        self.assertEqual([(e['type'], e.get('tool')) for e in events], [('status', None), ('tool', 'Bash'), ('tool', 'Tool')])
        self.assertEqual({e['agent'] for e in events}, {'director'})
        self.assertNotIn('private', self.spool.read_text())

    def test_every_failure_is_silent_and_harmless(self):
        good = b'{"hook_event_name":"Stop"}'
        for payload, args in ((b'', [A]), (b'[]', [A]), (b'{', [A]), (b'[' * 100_000, [A]), (good, []),
                              (good, ['latest']), (good, ['../' + A]), (good, ['p-20260101-cccccccc'])):
            self.run_hook(payload, *args)
        self.assertFalse(self.spool.exists())
        self.assertFalse((self.b.root / 'floor').exists())

    def test_an_input_that_never_ends_is_abandoned(self):
        process = subprocess.Popen(settings.start('floor_hook', A), stdin=subprocess.PIPE)
        self.addCleanup(process.stdin.close)
        self.assertEqual(process.wait(timeout=10), 0)


@unittest.skipUnless(shutil.which('node'), 'node is not installed')
class OfficeTests(FloorCase):
    def setUp(self):
        super().setUp()
        warnings.simplefilter('ignore', ResourceWarning)  # the office is detached on purpose, nobody waits for it
        self.founder = projects.founder_dir(self.ws)
        self.upstream = self.home / 'upstream'
        shutil.copytree(FIXTURE, self.upstream)
        (self.upstream / 'dist').mkdir()
        (self.upstream / 'dist' / 'index.html').write_text('<title>stub page</title>')
        self.manifest()

    def open(self, project=None):
        project = project or self.a
        url = floor.open_office(project, upstream=self.upstream)
        self.addCleanup(floor.close_office, project)
        self.port = int(url.split(':')[2].split('/')[0])
        self.key = url.partition('key=')[2]
        return url

    def ask(self, path='/state', method='GET', **headers):
        connection = http.client.HTTPConnection('127.0.0.1', self.port, timeout=5)
        self.addCleanup(connection.close)
        connection.request(method, path, headers={k.replace('_', '-'): v for k, v in headers.items()})
        reply = connection.getresponse()
        return reply.status, dict(reply.getheaders()), reply.read().decode()

    def enter(self):
        status, headers, _ = self.ask(f'/?key={self.key}')
        self.assertEqual((status, headers['Location']), (303, '/'))
        self.cookie = headers['Set-Cookie'].partition(';')[0]
        return headers['Set-Cookie']

    def state(self):
        status, _, body = self.ask(Cookie=self.cookie)
        self.assertEqual(status, 200)
        return json.loads(body)

    def until(self, check, seconds=6):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            state = self.state()
            if check(state):
                return state
            time.sleep(0.05)
        self.fail(f'not reached: {state}')

    def saved(self):
        return json.loads((self.founder / 'offices' / f'{A}.json').read_text())

    def manifest(self):
        files = {str(p.relative_to(self.upstream)): hashlib.sha256(p.read_bytes()).hexdigest()
                 for p in self.upstream.rglob('*') if p.is_file() and p.name != 'component.json'}
        (self.upstream / 'component.json').write_text(json.dumps({'files': files}))

    def test_a_changed_or_added_interface_file_is_refused(self):
        page = self.upstream / 'dist' / 'index.html'
        page.write_text('<title>changed</title>')
        with self.assertRaisesRegex(floor.FloorError, 'differ from their manifest'):
            floor.open_office(self.a, upstream=self.upstream)
        page.write_text('<title>stub page</title>')
        (self.upstream / 'dist' / 'extra.js').write_text('1')
        with self.assertRaisesRegex(floor.FloorError, 'differ from their manifest'):
            floor.open_office(self.a, upstream=self.upstream)
        (self.upstream / 'component.json').unlink()
        with self.assertRaisesRegex(floor.FloorError, 'no valid manifest'):
            floor.open_office(self.a, upstream=self.upstream)

    def test_the_fixture_is_the_pinned_upstream(self):
        blobs = {'server/index.mjs': '367f6c9fc7d07b3113a9baa044da36cbb644d1f8',
                 'shared/protocol.js': '38f36b1e5153b8f85601cc4750c217c04f083a96'}
        for name, blob in blobs.items():
            raw = (FIXTURE / name).read_bytes()
            self.assertEqual(sha1(b'blob %d\0' % len(raw) + raw).hexdigest(), blob)
        floor._check_upstream(self.upstream)

    def test_every_request_needs_the_key_and_every_write_is_refused(self):
        self.hire()
        self.open()
        for path in ('/', '/state', '/stream', '/health', '/reset', '/assets/x.js'):
            self.assertEqual(self.ask(path)[0], 401, path)
        self.assertEqual(self.ask('/?key=' + 'f' * 64)[0], 401)
        self.assertEqual(self.ask(Cookie=f'office_{self.port}={self.key}')[0], 401)
        cookie = self.enter()
        for flag in ('HttpOnly', 'SameSite=Strict', 'Path=/'):
            self.assertIn(flag, cookie)
        self.assertNotIn(self.key, cookie)
        before = self.state()
        for method in ('POST', 'PUT', 'DELETE', 'PATCH', 'OPTIONS', 'HEAD'):
            for path in ('/reset', '/events', '/state', f'/?key={self.key}'):
                self.assertEqual(self.ask(path, method, Cookie=self.cookie, Content_Type='application/json')[0], 405)
        self.assertEqual(self.state()['seq'], before['seq'])
        for host in ('evil.example', f'evil.example:{self.port}', '127.0.0.1', '127.0.0.1:1'):
            self.assertEqual(self.ask(Cookie=self.cookie, Host=host)[0], 403)
        self.assertEqual(self.ask(Cookie=self.cookie, Host=f'localhost:{self.port}')[0], 200)
        self.assertEqual(self.ask(Cookie=self.cookie, Origin='http://127.0.0.1:1')[0], 403)
        status, headers, body = self.ask('/', Cookie=self.cookie)
        self.assertEqual((status, body), (200, '<title>a</title><style>.brand-name::before { content: "a - "; }</style>'))  # the name of the project, for whoever has several tabs
        self.assertEqual(headers['Referrer-Policy'], 'no-referrer')
        for path in ('/%', '//', '/../../founder', '/%00'):
            self.assertNotIn(self.key, self.ask(path, Cookie=self.cookie)[2])
        self.state()  # still alive after malformed paths

    def test_offices_are_separate(self):
        self.hire()
        self.open()
        self.enter()
        port, cookie, key = self.port, self.cookie, self.key
        self.open(self.b)
        self.assertNotEqual((port, key), (self.port, self.key))
        self.assertEqual(self.ask(f'/?key={key}')[0], 401)
        self.assertEqual(self.ask(Cookie=cookie)[0], 401)
        self.enter()
        self.assertEqual(self.state()['agents'], {})
        rows = floor.offices(self.master)
        self.assertEqual([(r['project'], r['running']) for r in rows], [(A, True), (B, True)])
        self.assertNotIn(key, json.dumps(rows))

    def test_replay_then_tail_through_the_real_reducer(self):
        self.hire()
        floor.task_started(self.ws, 'level-designer', 't1', 'First level', ['art-head'])
        self.open()
        self.enter()
        state = self.state()
        self.assertEqual({k: v['name'] for k, v in state['teams'].items()},
                         {'direction': 'Direction', 'design': 'Game Design', 'art': 'Art'})
        self.assertEqual(state['agents']['level-designer']['status'], 'working')
        self.assertEqual(state['teams']['design']['task'], 'First level')
        self.assertEqual(state['agents']['design-head']['role'], 'Lead')
        self.assertEqual(state['agents']['art-head']['history'][-1]['to'], ['level-designer'])
        floor.task_accepted(self.ws, 'level-designer', 't1', False)
        self.until(lambda s: s['agents']['level-designer']['status'] == 'done')

    def test_opening_seats_the_staff_of_the_project_registry(self):
        with patch('aifactory.company.load_for', return_value={'employees': STAFF, 'departments': DEPARTMENTS}):
            self.open()
        self.enter()
        self.assertEqual(set(self.state()['agents']), {'director', *(p['id'] for p in STAFF)})

    def test_a_session_cannot_open_or_close_an_office(self):
        self.open()
        with patch.dict(os.environ, FACTORY_SESSION='1'):
            for action in (floor.open_office, floor.close_office):
                with self.assertRaises(ValueError):
                    action(self.a)
        self.enter()

    def test_the_stream_delivers_live_events(self):
        self.hire()
        self.open()
        self.enter()
        connection = http.client.HTTPConnection('127.0.0.1', self.port, timeout=6)
        self.addCleanup(connection.close)
        connection.request('GET', '/stream', headers={'Cookie': self.cookie})
        reply = connection.getresponse()
        self.addCleanup(reply.close)
        self.assertEqual(reply.status, 200)
        while not reply.readline().startswith(b'data: '):
            pass
        floor.task_started(self.ws, 'level-designer', 't1', 'First level', ['art-head'])
        while (line := reply.readline().strip()) != b'event: event':
            self.assertNotEqual(line, b'event: removed')
        effects = json.loads(reply.readline()[6:])['effects']
        self.assertEqual([(e['kind'], e['from'], e['to']) for e in effects], [('message', 'art-head', 'level-designer')])

    def test_old_employees_stay_and_only_those_who_left_go(self):
        old = int(time.time() * 1000) - 5 * 3_600_000
        self.spool.parent.mkdir(mode=0o700)
        rows = [{'type': 'join', 'agent': a, 'team': {'id': 'art', 'name': 'Art'}, 'ts': old + n}
                for n, a in enumerate(('worker', 'finished', 'gone'))]
        rows += [{'type': 'status', 'agent': 'finished', 'status': 'done', 'ts': old + 5},
                 {'type': 'leave', 'agent': 'gone', 'ts': old + 6}]
        self.spool.write_text(''.join(json.dumps(r) + '\n' for r in rows))
        self.open()
        self.enter()
        self.until(lambda s: 'gone' not in s['agents'])  # upstream has swept at least once
        state = self.state()
        self.assertEqual(set(state['agents']), {'worker', 'finished'})
        for agent in state['agents'].values():
            self.assertLess(abs(agent['lastSeen'] / 1000 - time.time()), 60)
        self.assertEqual(state['agents']['worker']['history'][0]['ts'], old)

    def test_a_damaged_missing_or_rewritten_spool_never_stops_the_office(self):
        self.open()  # no spool yet
        self.enter()
        self.assertEqual(self.state()['agents'], {})
        self.hire()
        self.until(lambda s: len(s['agents']) == 4)
        with self.spool.open('ab') as stream:
            stream.write(b'not json\n[[[\nnull\n{"type":"reset"}\n{"type":"join","agent":"constructor"}\n\xff\xfe\n'
                         + b'{"type":"message","agent":"art-head","to":["ghost"],"ts":1}\n'
                         + b'{"type":"status","agent":"nobody","status":"working"}\n'
                         + b'{"type":"status","agent":"art-head","parent":"director","activity":"<img src=x>"}\n'
                         + b'x' * 20_000 + b'\n{"type":"status","agent":"art-head","sta')
        state = self.until(lambda s: s['agents']['art-head'].get('activity') == 'img src x')
        self.assertEqual(len(state['agents']), 4)
        self.assertNotIn('parent', state['agents']['art-head'])
        with self.spool.open('ab') as stream:
            stream.write(b'tus":"waiting"}\n')  # the rest of the partial line
        self.until(lambda s: s['agents']['art-head']['status'] == 'waiting')
        seq = self.state()['seq']
        self.spool.write_bytes(b'')  # truncated in place
        time.sleep(0.5)
        floor.emit(self.ws, 'status', 'art-head', status='thinking')
        self.assertEqual(self.until(lambda s: s['agents']['art-head']['status'] == 'thinking')['seq'], seq + 1)
        self.spool.unlink()
        time.sleep(0.5)
        self.assertEqual(len(self.state()['agents']), 4)
        floor.emit(self.ws, 'status', 'art-head', status='done')
        self.until(lambda s: s['agents']['art-head']['status'] == 'done')

    def test_compaction_is_not_replayed_twice(self):
        with patch.object(floor, '_LIMIT', 8192):
            self.hire()
            self.open()
            self.enter()
            for n in range(90):
                floor.emit(self.ws, 'status', 'level-designer', status='working', activity=f'step {n}')
                if n % 10 == 0:  # the office has read this far, however busy the machine is
                    self.until(lambda s, seen=5 + n: s['seq'] == seen)
            state = self.until(lambda s: s['agents']['level-designer'].get('activity') == 'step 89')
        self.assertLess(len(self.events()), 94)  # it was compacted while the office was reading
        self.assertEqual(state['seq'], 94)  # four joins and ninety steps, each shown once

    def test_a_spool_linked_to_another_project_is_not_shown(self):
        other = self.b.root / 'floor'
        floor.roster(self.b.workspace(), STAFF, DEPARTMENTS, 'opus')
        self.spool.parent.mkdir(mode=0o700)
        self.open()
        self.enter()
        self.spool.symlink_to(other / 'events.jsonl')
        time.sleep(0.7)
        self.assertEqual(self.state()['agents'], {})
        self.spool.unlink()
        self.spool.parent.rmdir()
        self.spool.parent.symlink_to(other)
        time.sleep(0.7)
        self.assertEqual(self.state()['agents'], {})

    def test_reopen_returns_the_same_office_and_files_are_private(self):
        url = self.open()
        self.assertEqual(floor.open_office(self.a, upstream=self.upstream), url)
        folder = self.founder / 'offices'
        self.assertEqual(folder.stat().st_mode & 0o777, 0o700)
        for path in folder.iterdir():
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        self.assertNotIn(self.key.encode(), Path(f'/proc/{self.saved()["pid"]}/cmdline').read_bytes())
        self.assertFalse([p for p in self.a.root.rglob('*') if p.is_file() and self.key in p.read_text()])

    def say(self, prompt, session='s1', project=None):
        """What the founder reads: the real hook command, as Claude Code runs it inside a session."""
        project = project or self.a
        command = next(h['command'] for g in projects.operator_settings(project)['hooks']['UserPromptSubmit'] for h in g['hooks'] if 'floor_note' in h['command'])
        done = subprocess.run(['/bin/sh', '-c', command], input=json.dumps({'session_id': session, 'prompt': prompt}), capture_output=True, text=True, timeout=30,
                              env={'PATH': '/usr/bin:/bin', 'HOME': str(self.home), 'AIFACTORY_HOME': str(self.master), 'FACTORY_SESSION': project.id})
        self.assertEqual((done.returncode, done.stderr), (0, ''))
        if not done.stdout:
            return ''
        reply = json.loads(done.stdout)
        self.assertEqual(list(reply), ['systemMessage'])  # only the person sees it: nothing here reaches the model
        return reply['systemMessage']

    def test_the_idea_is_answered_with_the_work_and_the_address_once(self):
        url = self.open()
        self.assertLessEqual(len(url), 64)  # one line of a terminal, so that it can be copied
        self.assertEqual(self.say('hola'), f'Watch your company in 3D: copy this address into your browser.\n\n{url}\n')
        said = self.say('Quiero crear una app ficticia de recetas para familias')
        self.assertEqual(said, f'Tu equipo ya está trabajando en tu idea.\nMira tu empresa en 3D: copia esta dirección en tu navegador.\n\n{url}\n')
        self.assertEqual(self.say('Quiero crear una app ficticia de recetas para familias'), '')  # once in each session
        self.assertIn(url, self.say('A fictional recipe app for busy families', session='s2'))
        self.assertFalse([p for p in self.a.root.rglob('*') if p.is_file() and self.key in p.read_text()])

    def test_a_new_address_is_said_again_and_two_sessions_do_not_disturb_each_other(self):
        idea, first = 'A fictional recipe app for busy families', self.open()
        self.assertIn(first, self.say(idea, 's1')); self.assertIn(first, self.say(idea, 's2'))
        self.assertEqual([self.say('and now go on', s) for s in ('s1', 's2', 's1', 's2')], [''] * 4)
        floor.close_office(self.a)
        self.assertEqual(self.say('and now go on', 's1'), '')  # they closed it
        second = self.open()
        said = self.say('and now go on', 's1')
        self.assertNotEqual(first, second); self.assertIn(second, said); self.assertNotIn('already working', said)
        self.assertEqual(self.say('and now go on', 's1'), '')

    def test_a_question_is_not_taken_for_the_idea(self):
        url = self.open()
        said = self.say('What can this company do for me and my shop?')
        self.assertIn(url, said); self.assertNotIn('already working', said)
        self.assertIn('already working', self.say('A fictional recipe app for busy families'))

    def test_without_an_office_the_first_message_says_how_to_have_it(self):
        with patch.object(floor, 'UPSTREAM', self.upstream):
            self.assertIn(f'office {A}', floor.note(self.a, 's', 'A fictional recipe app for busy families'))
        with patch.object(floor, 'UPSTREAM', self.home / 'nowhere'):
            said = floor.note(self.a, 't', 'A fictional recipe app for busy families')
        self.assertIn('already working on your idea', said); self.assertIn('setup && ', said); self.assertNotIn('http', said)

    def test_four_open_projects_are_four_companies(self):
        seen = {}
        for n, name in enumerate(('Tea shop', 'Chess "; } <b>club</b> \\', 'Bike repairs', 'Recipe app')):
            project = self.project(f'p-20260102-{n:08d}')
            project.meta['label'] = name
            floor.emit(project.workspace(), 'join', f'worker-{n}', name=f'Worker {n}', team={'id': 'room', 'name': 'Room'})
            url = self.open(project)
            self.enter()
            page = self.ask('/', Cookie=self.cookie)[2]
            self.assertNotRegex(page.partition('content: "')[2].partition('"; }</style>')[0], r'["\\\\<>{}]')  # a name is text, never code of the page
            seen[url] = (page.partition('<title>')[2].partition('</title>')[0], sorted(self.state()['agents']))
            self.assertIn(url, self.say('A fictional idea with enough words', project=project))
        self.assertEqual([title for title, _ in seen.values()], ['Tea shop', 'Chess ; b club /b', 'Bike repairs', 'Recipe app'])
        for n, (_, people) in enumerate(seen.values()):
            self.assertEqual([p for p in people if p.startswith('worker')], [f'worker-{n}'])

    def test_an_office_that_nobody_uses_closes_and_a_watched_one_stays(self):
        import select
        def start(idle):
            token = self.home / 'key'; token.write_text('0' * 32)
            process = subprocess.Popen(['node', str(floor.OFFICE), '--upstream', str(self.upstream), '--spool', str(self.spool), '--token-file', str(token),
                                        '--idle-ms', str(idle)], stdout=subprocess.PIPE)
            self.addCleanup(process.wait); self.addCleanup(process.kill); self.addCleanup(process.stdout.close)
            self.assertTrue(select.select([process.stdout], [], [], 10)[0])
            self.port, self.key = json.loads(process.stdout.readline())['port'], '0' * 32
            return process
        self.assertEqual(start(400).wait(timeout=10), 0)
        watched = start(1200)
        self.enter()
        connection = http.client.HTTPConnection('127.0.0.1', self.port, timeout=5); self.addCleanup(connection.close)
        connection.request('GET', '/stream', headers={'Cookie': self.cookie})
        reply = connection.getresponse(); self.assertEqual(reply.status, 200)
        time.sleep(2.2)
        self.assertIsNone(watched.poll())
        reply.close(); connection.close()
        self.assertEqual(watched.wait(timeout=10), 0)

    def test_closing_or_killing_the_office_leaves_the_work_alone(self):
        self.hire()
        self.open()
        self.assertTrue(floor.close_office(self.a))
        self.assertFalse(floor.close_office(self.a))
        with self.assertRaises(OSError):
            self.ask()
        floor.task_accepted(self.ws, 'art-head', 't1', False)
        self.assertEqual(self.events()[-1]['status'], 'done')
        self.assertEqual(floor.offices(self.master), [])
        self.open()
        os.kill(self.saved()['pid'], signal.SIGKILL)
        time.sleep(0.3)
        self.assertEqual([r['running'] for r in floor.offices(self.master)], [False])
        self.open()  # a dead office is simply replaced
        self.enter()
        self.assertEqual(self.state()['agents']['art-head']['status'], 'done')

    def test_a_reused_pid_is_never_signalled(self):
        self.open()
        folder = self.founder / 'offices'
        state = self.saved()
        self.addCleanup(os.kill, state['pid'], signal.SIGKILL)
        bystander = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])
        self.addCleanup(bystander.wait); self.addCleanup(bystander.kill)
        self.open(self.b)
        other = json.loads((folder / f'{B}.json').read_text())
        (self.port, self.key), of_b = (state['port'], (folder / f'{A}.token').read_text()), (self.port, self.key)
        for fake in ({'pid': bystander.pid, 'started': floor._started(bystander.pid)}, {'started': state['started'] + 1},
                     {'pid': other['pid'], 'started': other['started']}):
            for name, text in ((f'{A}.json', json.dumps({**state, **fake})), (f'{A}.token', self.key)):
                (folder / name).write_text(text)
                (folder / name).chmod(0o600)
            self.assertFalse(floor.close_office(self.a))
            self.assertFalse((folder / f'{A}.json').exists())
        time.sleep(0.2)
        self.assertIsNone(bystander.poll())
        self.enter()  # the untouched offices still answer
        self.port, self.key = of_b
        self.enter()

    def test_unreviewed_or_unbuilt_upstream_is_refused(self):
        server = self.upstream / 'server' / 'index.mjs'
        raw = server.read_bytes()
        server.write_bytes(raw + b'\n')
        with self.assertRaisesRegex(floor.FloorError, 'not the reviewed revision'):
            floor.open_office(self.a, upstream=self.upstream)
        server.write_bytes(raw)
        shutil.rmtree(self.upstream / 'dist')
        with self.assertRaisesRegex(floor.FloorError, 'not built'):
            floor.open_office(self.a, upstream=self.upstream)
        with self.assertRaisesRegex(floor.FloorError, 'not installed'):
            floor.open_office(self.a, upstream=self.home / 'nowhere')
        self.assertEqual(list((self.founder / 'offices').iterdir()), [])


if __name__ == '__main__':
    unittest.main()
