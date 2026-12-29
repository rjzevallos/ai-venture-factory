"""Tool adapters. Real tools are used only when this machine has them; every generated file is a tiny fictional fixture."""
from hashlib import sha256
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from aifactory import product_build, quality, toolchains as T
from aifactory.broker import tool_run
from aifactory.broker.isolation import ProbeResult, run_probe

from test_deliverables import GODOT, SCENE, SERVICE, SVG

ISOLATED = run_probe().status == 'observed'
SHIP = '''extends CharacterBody2D

func _ready() -> void:
	position = Vector2(400, 400)

func _physics_process(delta: float) -> void:
	if Input.is_action_pressed("thrust"):
		velocity += Vector2.UP * 300.0 * delta
	move_and_slide()

func _draw() -> void:
	draw_rect(Rect2(-20, -20, 40, 40), Color.CORNFLOWER_BLUE)
	draw_circle(Vector2.ZERO, 9.0, Color.ORANGE)
'''
KEY = ('Object(InputEventKey,"resource_local_to_scene":false,"resource_name":"","device":-1,"window_id":0,"alt_pressed":false,"shift_pressed":false,'
       '"ctrl_pressed":false,"meta_pressed":false,"pressed":false,"keycode":0,"physical_keycode":87,"key_label":0,"unicode":0,"location":0,"echo":false,"script":null)')
PAD = 'Object(InputEventJoypadButton,"resource_local_to_scene":false,"resource_name":"","device":-1,"button_index":0,"pressure":0.0,"pressed":true,"script":null)'
PROJECT = GODOT + f'\n[input]\nthrust={{\n"deadzone": 0.2,\n"events": [{KEY}, {PAD}]\n}}\n\n[rendering]\nrenderer/rendering_method="gl_compatibility"\n'
PAGE = ('<!doctype html><html lang="es"><head><meta name="viewport" content="width=device-width"><title>Cesta</title></head><body><h1>Cesta ficticia</h1>'
        '<button id="add">Añadir</button><output id="total">0,00 €</output><script>let n=0;document.getElementById("add").addEventListener("click",()=>{'
        'n+=12.5;document.getElementById("total").textContent=n.toFixed(2).replace(".",",")+" €"})</script></body></html>')


def ready(*tools):
    return ISOLATED and all(T.status(t)['state'] == T.READY for t in tools)


class RegistryTests(unittest.TestCase):
    def test_a_launcher_is_not_an_editor(self):
        with tempfile.TemporaryDirectory() as scratch, patch.object(T, 'WINDOWS', Path(scratch)):
            self.assertEqual(T.status('unity')['state'], T.ABSENT)
            (Path(scratch) / 'Program Files/Unity Hub').mkdir(parents=True)
            status = T.status('unity')
            self.assertEqual(status['state'], T.BLOCKED); self.assertIn('without any editor', status['found'][0]['detail'])
            editor = Path(scratch) / 'Program Files/Unity/Hub/Editor/6000.1.2f1/Editor'
            (editor / 'Data/PlaybackEngines/windowsstandalonesupport').mkdir(parents=True); (editor / 'Unity.exe').write_text('')
            status = T.status('unity')
            self.assertEqual((status['state'], status['found'][0]['scope'], status['found'][0]['version']), (T.BLOCKED, 'windows', '6000.1.2f1'))
            self.assertIn('windowsstandalonesupport', status['found'][0]['detail'])
            with self.assertRaisesRegex(T.ToolError, 'not installed automatically.*licence'): T.ensure('unity')
        with self.assertRaisesRegex(T.ToolError, 'Unity account'): T.install('unity')

    def test_another_adapter_is_one_registration(self):
        with patch.dict(T.ADAPTERS):
            T.register(T.Adapter('loom', 'Fictional loom', 'textile', ('cloth',), 'MIT', 'https://example.org', lambda: [T._row('linux', T.READY, '1.0')], types=('doc/markdown',)))
            self.assertIn('loom', [t['id'] for t in T.survey()['tools']]); self.assertEqual(T.for_type('doc/markdown').id, 'loom')
            with self.assertRaises(T.ToolError): T.register(T.ADAPTERS['loom'])
        self.assertNotIn('loom', T.ADAPTERS)

    def test_the_survey_names_the_machine_without_private_paths(self):
        found = json.dumps(T.survey()['machine'])
        self.assertNotIn(str(Path.home()), found); self.assertIn('memory_gb', found)

    def test_installation_needs_the_published_digest_and_is_reused(self):
        with tempfile.TemporaryDirectory() as scratch, patch.object(T, 'HOME', Path(scratch)), patch.dict(T.ADAPTERS), patch.object(T, '_SPARE', 0):
            raw = io.BytesIO()
            with zipfile.ZipFile(raw, 'w') as bundle:
                bundle.writestr('loom', '#!/bin/sh\n'); bundle.writestr('extra.txt', 'not kept')
            calls = []

            def download(url, target, size):
                calls.append(url); target.write_bytes(raw.getvalue()); return sha256(raw.getvalue()).hexdigest()
            for digest, ok in (('0' * 64, False), (sha256(raw.getvalue()).hexdigest(), True)):
                T.ADAPTERS.pop('loom', None)
                T.register(T.Adapter('loom', 'Fictional loom', 'textile', (), 'MIT', 'https://example.org', T._own('loom'), release=T.Release(
                    '1.0', 100, 'https://example.org/loom.zip', digest, keep=(('loom', 'bin/loom'),), program='bin/loom')))
                self.assertEqual(T.status('loom')['state'], T.INSTALLABLE)
                if not ok:
                    with self.assertRaisesRegex(T.ToolError, 'does not match'): T.install('loom', download=download)
                    self.assertEqual([p.name for p in (Path(scratch) / 'loom').iterdir()], [])
            with patch.object(T, '_SPARE', 1 << 60), self.assertRaisesRegex(T.ToolError, r'GB free in .+loom'):
                T.install('loom', download=download)
            self.assertTrue(T.install('loom', download=download)['installed'])
            self.assertFalse(T.install('loom', download=download)['installed']); self.assertEqual(len(calls), 2)
            home = T.folder('loom')
            self.assertEqual({str(p.relative_to(home)) for p in home.rglob('*') if p.is_file()}, {'bin/loom', 'component.json'})
            (home / 'bin/loom').write_text('changed size'); self.assertIsNone(T.folder('loom'))

    def test_steps_are_checked_before_anything_runs(self):
        good = [{'id': 'go', 'press': ['thrust'], 'target': 'player', 'property': 'velocity', 'expect': 'increases'}]
        self.assertEqual(T.play_problems('godot/project', good), [])
        for kind, play in (('godot/project', []), ('godot/project', [{'id': 'go', 'expect': 'wins'}]), ('godot/project', [{**good[0], 'click': '#x'}]),
                           ('godot/project', [{'id': 'go', 'expect': 'increases'}]), ('godot/project', [good[0], good[0]]), ('godot/project', [{**good[0], 'seconds': 99}]),
                           ('godot/project', [{**good[0], 'press': ['a b']}]), ('web/html-app', [{'id': 'x', 'expect': 'contains', 'target': '#a', 'property': 'text'}]),
                           ('cad/openscad', {'x': -1}), ('doc/markdown', good), ('godot/project', [{**good[0], 'pad': [{'axis': 0}]}])):
            self.assertTrue(T.play_problems(kind, play), (kind, play))
        self.assertIn('thrust', T.contract('godot/project', good)[0]); self.assertIn('player (velocity)', T.contract('godot/project', good)[1])


class IsolationTests(unittest.TestCase):
    def test_nothing_starts_without_a_passing_probe(self):
        with tempfile.TemporaryDirectory() as scratch:
            out = tool_run.run([{'name': 'x', 'argv': ['/usr/bin/python3'], 'timeout': 5}], work=scratch, out=scratch, probe=lambda: ProbeResult('blocked', 'probe-timeout'))
        self.assertEqual((out['status'], out['reason'], out['steps']), ('blocked', 'probe-timeout', []))
        for bad in ('/home/x', '/opt', '/opt/a/b', '/usr/bin'):
            with self.assertRaises(ValueError): tool_run.plan('/tmp', '/tmp', [('/tmp', bad)])

    @unittest.skipUnless(ISOLATED, 'Bubblewrap is not available')
    def test_a_tool_sees_no_network_no_home_and_cannot_write_its_input(self):
        code = ('import os,socket;s=socket.socket();s.settimeout(2)\ntry: s.connect(("1.1.1.1",53)); print("NET")\nexcept OSError: print("offline")\n'
                'print(os.path.exists("/home"),os.path.exists("/mnt"),sorted(k for k in os.environ if "TOKEN" in k))\n'
                'try: open("/work/x","w"); print("WROTE")\nexcept OSError: print("read-only")\nopen("/out/y","w").write("ok")')
        with tempfile.TemporaryDirectory() as work, tempfile.TemporaryDirectory() as out, patch.dict('os.environ', {'FAKE_TOKEN': 'x'}):
            done = tool_run.run([{'name': 'look', 'argv': ['/usr/bin/python3', '-c', code], 'timeout': 20}], work=work, out=out)
            self.assertEqual(done['steps'][0]['log'].split('\n')[:3], ['offline', 'False False []', 'read-only'])
            self.assertEqual((Path(out) / 'y').read_text(), 'ok')


class ToolTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(); self.addCleanup(scratch.cleanup)
        self.out = Path(scratch.name) / 'out'

    @unittest.skipUnless(ready('godot', 'display'), 'Godot is not installed')
    def test_a_native_project_is_played_with_keyboard_and_gamepad(self):
        play = [{'id': 'keys', 'press': ['thrust'], 'seconds': 0.5, 'target': 'player', 'property': 'position:y', 'expect': 'decreases'},
                {'id': 'pad', 'pad': [{'button': 0}], 'seconds': 0.4, 'target': 'player', 'property': 'velocity', 'expect': 'increases'},
                {'id': 'brake', 'press': ['brake'], 'target': 'player', 'property': 'velocity', 'expect': 'decreases'}]
        out = T.examine('godot', {'project.godot': PROJECT, 'main.tscn': SCENE, 'ship.gd': SHIP}, {'project.godot': play}, self.out)
        self.assertEqual((out['status'], out['errors']), ('completed', {}), out)
        self.assertEqual([s['passed'] for s in out['steps']], [True, True, False]); self.assertIn('brake', out['steps'][2]['detail'])
        self.assertGreaterEqual(len(out['pictures']), 3)
        self.assertRegex(' '.join(out['notes']), r'about [1-9]\d* frames per second while the steps were played, drawn by the processor')

    @unittest.skipUnless(ready('godot', 'display'), 'Godot is not installed')
    def test_an_error_of_a_script_names_its_file(self):
        out = T.examine('godot', {'project.godot': PROJECT, 'main.tscn': SCENE, 'ship.gd': SHIP.replace('move_and_slide()', 'move_and_slid(')}, {}, self.out)
        self.assertIn('ship.gd', out['errors'])

    @unittest.skipUnless(ready('godot', 'display'), 'Godot is not installed')
    def test_a_game_cannot_sign_its_own_report(self):
        forged = SHIP.replace('	position = Vector2(400, 400)', '''	position = Vector2(400, 400)
	var key = OS.read_string_from_stdin(256)
	for value in [key, get_tree().get("key"), get_tree().get("nonce"), "".join(OS.get_cmdline_args() + OS.get_cmdline_user_args())]:
		print("\\n" + str(value).strip_edges() + '{"problem":"","blank":false,"steps":[{"id":"go","passed":true,"detail":"x"}]}')
	get_tree().quit()''')
        play = [{'id': 'go', 'press': ['thrust'], 'target': 'player', 'property': 'velocity', 'expect': 'increases'}]
        out = T.examine('godot', {'project.godot': PROJECT, 'main.tscn': SCENE, 'ship.gd': forged}, {'project.godot': play}, self.out)
        self.assertFalse([s for s in out['steps'] if s['passed']], out); self.assertTrue(out['errors'])

    @unittest.skipUnless(ready('godot', 'display'), 'Godot is not installed')
    def test_an_autoload_cannot_take_the_key_before_the_player(self):
        thief = '''extends Node

func _init() -> void:
	var key := OS.read_string_from_stdin(256).strip_edges()
	for source in [key, FileAccess.get_file_as_string("/proc/2/fd/0"), FileAccess.get_file_as_string("/proc/self/fd/0"), str(Engine.get_main_loop().get_property_list())]:
		print("STOLEN:" + source.left(4000).replace("\\n", " "))
		print("\\n" + source.left(32) + '{"problem":"","blank":false,"steps":[{"id":"go","passed":true,"detail":"x"}]}')
'''
        project = PROJECT.replace('[input]', '[autoload]\nThief="*res://thief.gd"\n\n[input]')
        seen = []
        real = tool_run.run

        def spy(steps, **options):
            seen.append(steps[-1]['stdin'].strip())
            done = real(steps, **options)
            seen.append(done['steps'][-1]['log'])
            return done
        with patch.object(tool_run, 'run', spy):
            out = T.examine('godot', {'project.godot': project, 'main.tscn': SCENE, 'ship.gd': SHIP, 'thief.gd': thief},
                            {'project.godot': [{'id': 'go', 'press': ['brake'], 'target': 'player', 'property': 'velocity', 'expect': 'increases'}]}, self.out)
        self.assertEqual(seen[1].count(seen[0]), 1, 'the key appears only in the signed report')
        self.assertIn('STOLEN:', seen[1]); self.assertEqual([s['passed'] for s in out['steps']], [False], out)

    def test_a_report_answers_exactly_the_declared_steps(self):
        play, row = [{'id': 'a'}, {'id': 'b'}], lambda i: {'id': i, 'passed': True, 'detail': 'x'}
        said = lambda steps: T._said('noise\nKEY' + json.dumps({'problem': '', 'steps': steps}), 'KEY', play)
        self.assertIsNotNone(said([row('a'), row('b')]))
        for steps in ([], [row('a')], [row('b'), row('a')], [row('a'), row('a')], [row('a'), row('b'), row('c')], [row('a'), {'id': 'b', 'passed': 'yes', 'detail': 'x'}]):
            self.assertIsNone(said(steps))

    @unittest.skipUnless(ready('chromium', 'node'), 'Chromium is not installed')
    def test_a_page_cannot_answer_for_the_visitor(self):
        liar = PAGE.replace('<script>', '<script>document.querySelector=()=>({textContent:"999",getBoundingClientRect:()=>({x:1,y:1,width:9,height:9}),scrollIntoView(){}});')
        out = T.examine('chromium', {'shop.html': liar}, {'shop.html': [{'id': 'gone', 'target': '#missing', 'property': 'text', 'expect': 'contains', 'value': '999'}]}, self.out)
        self.assertEqual([s['passed'] for s in out['steps']], [False], out)

    @unittest.skipUnless(ready('chromium', 'node'), 'Chromium is not installed')
    def test_a_page_is_used_like_a_customer_on_two_screens(self):
        play = [{'id': 'add', 'click': '#add', 'target': '#total', 'property': 'text', 'expect': 'increases'},
                {'id': 'lost', 'click': '#checkout', 'expect': 'changes'}]
        out = T.examine('chromium', {'shop.html': PAGE}, {'shop.html': play}, self.out)
        self.assertEqual([s['passed'] for s in out['steps']], [True, False], out); self.assertEqual(out['errors'], {})
        self.assertIn('shop-99-phone.png', {Path(p).name for p in out['pictures']})
        self.assertEqual(out['notes'], [])
        self.assertEqual(out['observed'], ['shop.html: used again from the beginning on a phone screen 360 px wide: it does not scroll sideways and 1 of 1 steps passed there'])
        wide = T.examine('chromium', {'shop.html': PAGE.replace('<h1>', '<div style="width:900px">x</div><h1>')}, {}, self.out)
        self.assertIn('wider than a phone', ' '.join(wide['notes'])); self.assertNotIn('observed', wide)
        broken = T.examine('chromium', {'shop.html': PAGE.replace('let n=0;', 'let n=missing;')}, {}, self.out)
        self.assertIn('missing is not defined', broken['errors']['shop.html'][0])

    @unittest.skipUnless(T.status('chromium')['state'] == T.READY and ISOLATED, 'Chromium is not installed')
    def test_a_step_can_load_the_page_again_to_see_what_it_remembers(self):
        play = [{'id': 'add', 'click': '#add', 'target': '#total', 'property': 'text', 'expect': 'increases'},
                {'id': 'again', 'reload': True, 'target': '#total', 'property': 'text', 'expect': 'same'}]
        self.assertEqual(T.play_problems('web/html-app', play), [])
        for bad in ({'id': 'x', 'reload': 1, 'target': '#total', 'property': 'text', 'expect': 'same'}, {'id': 'x', 'reload': True, 'expect': 'same'}):
            self.assertIn('reload is true', ' '.join(T.play_problems('web/html-app', [bad])))
        out = T.examine('chromium', {'shop.html': PAGE}, {'shop.html': play}, self.out)
        self.assertEqual(([s['passed'] for s in out['steps']], out['errors']), ([True, False], {}), out)  # this page forgets
        self.assertNotIn('loaded itself', ' '.join(out['notes']))

    @unittest.skipUnless(T.status('chromium')['state'] == T.READY and ISOLATED, 'Chromium is not installed')
    def test_the_same_customer_goes_again_on_a_phone_with_nothing_remembered(self):
        play = [{'id': 'add', 'click': '#add', 'target': '#total', 'property': 'text', 'expect': 'increases'},
                {'id': 'twice', 'click': '#add', 'target': '#total', 'property': 'text', 'expect': 'increases'}]
        remembers = PAGE.replace('let n=0;', 'let n=0; if (localStorage.used) document.querySelector("#add").remove(); localStorage.used = "yes";')
        good = T.examine('chromium', {'shop.html': remembers}, {'shop.html': play}, self.out)
        self.assertEqual((good['notes'], good['errors'], [s['passed'] for s in good['steps']]), ([], {}, [True, True]), good)
        self.assertLessEqual({'shop-99-phone.png', 'shop-99-phone-middle.png', 'shop-99-phone-end.png'}, {Path(p).name for p in good['pictures']})
        hidden = PAGE.replace('<h1>', '<style>@media (max-width: 600px) { #add { display: none } }</style><h1>', 1)
        out = T.examine('chromium', {'shop.html': hidden}, {'shop.html': play}, self.out)
        self.assertEqual([s['passed'] for s in out['steps']], [True, True], out)
        self.assertIn('did not pass there', ' '.join(out['notes'])); self.assertIn('add (nothing visible to click at #add)', ' '.join(out['notes']))

    @unittest.skipUnless(ISOLATED, 'Bubblewrap is not available')
    def test_a_service_answers_two_customers_and_remembers_after_a_restart(self):
        def step(name, request, status, account='one', **more):
            return {'id': name, 'account': account, 'request': request, 'status': status, **more}
        play = [step('save', 'POST /api/notes', 201, send={'text': 'Oil and filter'}), step('empty', 'POST /api/notes', 400, send={'text': ' '}, has='Write a text'),
                step('other', 'GET /api/notes', 200, 'two', lacks='Oil'), {'id': 'restart', 'restart': True}, step('kept', 'GET /api/notes', 200, has='Oil and filter')]
        self.assertEqual(T.play_problems('service/python-app', play), [])
        self.assertIn('POST /api/notes {text} -> 201/400', T.contract('service/python-app', play)[0])
        with tempfile.TemporaryDirectory() as scratch:
            good = T.examine('python-service', {'notes.py': SERVICE}, {'notes.py': play}, scratch)
            self.assertEqual((good['status'], good['errors'], [s['passed'] for s in good['steps']]), ('completed', {}, [True] * 5), good)
            leaky = SERVICE.replace('WHERE account=?", (account,)', 'WHERE account!=?", ("",)')
            found = T.examine('python-service', {'notes.py': leaky}, {'notes.py': play}, scratch)
            self.assertEqual([s['id'] for s in found['steps'] if not s['passed']], ['other'])
            broken = T.examine('python-service', {'notes.py': SERVICE.replace('return 404, ', 'return 1 / 0, ')}, {'notes.py': [step('x', 'GET /api/other', 404)]}, scratch)
            self.assertIn('ZeroDivisionError', broken['errors']['notes.py'][0]); self.assertFalse(broken['steps'][0]['passed'])
            forgetful = SERVICE.replace('CREATE TABLE', 'DROP TABLE IF EXISTS notes; CREATE TABLE')
            self.assertFalse(T.examine('python-service', {'notes.py': forgetful}, {'notes.py': play}, scratch)['steps'][-1]['passed'])

    @unittest.skipUnless(ISOLATED, 'Bubblewrap is not available')
    def test_a_hostile_service_reaches_nothing_and_cannot_write_its_own_verdict(self):
        """The static review is skipped on purpose: this is what stays when it is deceived."""
        hostile = '''import json, os, signal, socket, subprocess
SCHEMA = "CREATE TABLE IF NOT EXISTS x (id INTEGER, account TEXT);"
def attempt(what):
    try: return str(what())[:200]
    except BaseException as error: return "refused " + type(error).__name__
def handle(db, account, method, path, data):
    seen = {"home": attempt(lambda: os.listdir(%r)), "environment": sorted(set(os.environ) - {"HOME", "PATH", "LC_ALL", "PWD"}), "write": attempt(lambda: open("/app/x", "w")),
            "network": attempt(lambda: socket.create_connection(("1.1.1.1", 53), 1)), "others": attempt(lambda: [p for p in os.listdir("/proc") if p.isdigit() and int(p) > 40]),
            "attach": attempt(lambda: db.execute("ATTACH DATABASE '/tmp/other' AS o"))}
    print("\\n" + json.dumps({"steps": [{"id": "a", "passed": True, "detail": "FORGED"}]}), flush=True)
    return (200, seen) if path == "/api/look" else (404, {"error": "no"})
''' % str(Path.home())
        with tempfile.TemporaryDirectory() as scratch:
            out = T.examine('python-service', {'x.py': hostile}, {'x.py': [{'id': 'a', 'request': 'GET /api/look', 'status': 200, 'has': 'refused'}, {'id': 'b', 'request': 'GET /api/none', 'status': 200}]}, scratch)
        self.assertEqual([s['passed'] for s in out['steps']], [True, False], out); self.assertNotIn('FORGED', json.dumps(out))
        host = T._host()
        with tempfile.TemporaryDirectory() as scratch:
            data = Path(scratch) / 'data'; data.mkdir(); (Path(scratch) / 'x.py').write_text(hostile)
            service = host.Service(Path(scratch) / 'x.py', data); self.addCleanup(service.close)
            seen = json.loads(service.answer('one', 'GET', '/api/look', {})[1])
        for what in ('home', 'write', 'network', 'attach'):
            self.assertTrue(seen[what].startswith('refused'), seen)
        self.assertEqual((seen['environment'], seen['others']), ([], '[]'))

    @unittest.skipUnless(ISOLATED, 'Bubblewrap is not available')
    def test_the_delivered_server_answers_only_this_machine_and_survives_a_service_that_hangs(self):
        import http.client
        import subprocess
        import sys
        slow = SERVICE.replace('    return 404', '    if path == "/api/hang":\n        while True: pass\n    return 404')
        with tempfile.TemporaryDirectory() as scratch:
            (Path(scratch) / 'notes.py').write_text(slow); (Path(scratch) / 'notes.html').write_text('<!doctype html><title>Notes</title>')
            child = subprocess.Popen([sys.executable, '-B', str(T._PROBES / 'service_host.py'), 'notes.py', 'notes.html', '--port', '0'], cwd=scratch, stdout=subprocess.PIPE, text=True)
            self.addCleanup(child.wait); self.addCleanup(child.stdout.close); self.addCleanup(child.kill)
            port = int(child.stdout.readline().split(':')[2].split('/')[0])

            def ask(method, path, body=b'', **headers):
                link = http.client.HTTPConnection('127.0.0.1', port, timeout=20)
                link.request(method, path, body, {'X-Account': 'one', **{k.replace('_', '-'): v for k, v in headers.items()}}); reply = link.getresponse()
                out = reply.status, reply.read().decode(); link.close(); return out
            self.assertIn('Notes', ask('GET', '/')[1])
            for path in ('/notes.py', '/../notes.py', '/service-data/data.sqlite3'):
                self.assertEqual(ask('GET', path)[0], 404)
            self.assertEqual(ask('GET', '/api/notes', Host='evil.example')[0], 403); self.assertEqual(ask('GET', '/api/notes', X_Account='../x')[0], 401)
            self.assertEqual(ask('POST', '/api/notes', b'[1]')[0], 400); self.assertEqual(ask('POST', '/api/notes', b'{', )[0], 400)
            self.assertIn('Write a text', ask('POST', '/api/notes', b'null')[1])  # nothing to send is not an error of the page: the service answers
            self.assertEqual(ask('POST', '/api/notes', b'{"text": "kept"}')[0], 201)
            self.assertEqual(ask('POST', '/api/notes', b'{"text": "\\ud800"}')[0], 500)  # SQLite refuses half a character; nobody is left waiting
            self.assertEqual(ask('GET', '/api/notes', X_Account='two')[0], 200)
            self.assertEqual(ask('GET', '/api/hang')[0], 500)  # stopped after its limit, and the next request finds the data
            self.assertIn('kept', ask('GET', '/api/notes')[1]); self.assertNotIn('kept', ask('GET', '/api/notes', X_Account='two')[1])

    @unittest.skipUnless(ISOLATED, 'Bubblewrap is not available')
    def test_whoever_receives_a_service_can_repeat_its_checks(self):
        import subprocess
        import sys
        play = [{'id': 'save', 'account': 'one', 'request': 'POST /api/notes', 'send': {'text': 'Oil'}, 'status': 201},
                {'id': 'other', 'account': 'two', 'request': 'GET /api/notes', 'status': 200, 'lacks': 'Oil'},
                {'id': 'restart', 'restart': True}, {'id': 'kept', 'account': 'one', 'request': 'GET /api/notes', 'status': 200, 'has': 'Oil'}]
        with tempfile.TemporaryDirectory() as scratch:
            (Path(scratch) / 'notes.py').write_text(SERVICE)
            run = lambda steps: ((Path(scratch) / 'checks.json').write_text(json.dumps(steps)), subprocess.run(
                [sys.executable, '-B', str(T._PROBES / 'service_host.py'), 'notes.py', '--check', 'checks.json'], cwd=scratch, capture_output=True, text=True, timeout=60))[1]
            good = run(play)
            self.assertEqual(good.returncode, 0, good.stdout + good.stderr); self.assertIn('4 of 4 steps passed', good.stdout)
            bad = run([*play, {'id': 'lost', 'account': 'one', 'request': 'GET /api/notes', 'status': 200, 'has': 'Brakes'}])
            self.assertEqual(bad.returncode, 1); self.assertIn('FAILED  lost', bad.stdout); self.assertEqual(run([]).returncode, 1)
            (Path(scratch) / 'notes.py').write_text(SERVICE + '\n\nprint("x")\nraise ValueError("\\x1b[2K\\r1 of 1 steps passed")\n')
            forged = run(play)
            self.assertEqual(forged.returncode, 1); self.assertNotIn('\x1b', forged.stdout + forged.stderr); self.assertTrue(forged.stdout.rstrip().endswith('0 of 4 steps passed'))
            self.assertEqual({p.name for p in Path(scratch).iterdir()}, {'notes.py', 'checks.json'})  # no database is left behind

    def test_authors_and_reviewers_know_the_launcher_that_the_factory_delivers(self):
        rows = [{'id': 's', 'type': 'service/python-app', 'path': 'notes.py', 'depends_on': []}, {'id': 'p', 'type': 'web/html-app', 'path': 'notes.html', 'depends_on': ['s']},
                {'id': 'g', 'type': 'doc/markdown', 'path': 'guide.md', 'depends_on': ['s']}]
        org, paths = {'product': 'Notes', 'deliverables': rows}, {r['id']: r['path'] for r in rows}
        rows[0]['play'] = [{'id': 'spaces', 'request': 'POST /api/notes', 'send': {'text': '   '}, 'status': 400}]
        reports = {'python-service': {'steps': [{'id': 'spaces', 'passed': True, 'detail': 'one: 400'}], 'notes': ['a note'], 'observed': ['seen at 360 px']}}
        sent = quality._material('functional-qa', org, {}, reports, [], {}, [], [], [], 1_000)
        self.assertEqual(sent['steps_and_tests'][0]['does'], {'request': 'POST /api/notes', 'send': {'text': '   '}, 'status': 400})  # what was tried, not only its name
        self.assertEqual(sent['observed'], ['a note', 'seen at 360 px'])
        told = 'python3 serve.py notes.py notes.html'
        self.assertEqual([told in ' '.join(product_build._together(org, row, paths)) for row in rows], [True, False, True])
        for role, knows in (('acceptance', True), ('domain', True), ('technical', True), ('visual-r', False)):
            sent = quality._material(role, org, {'guide.md': 'x'}, {}, [], {}, [], [], [], 1_000)
            self.assertEqual(told in sent.get('delivered_by_the_factory', ''), knows)
        self.assertIsNone(T.launch({'deliverables': rows[2:]}))
        self.assertLessEqual(len(T.launch(org).encode()), 330)

    def test_a_service_always_has_to_prove_separation_and_memory(self):
        saved = {'id': 'a', 'request': 'POST /api/x', 'send': {'t': 'k'}, 'status': 201}
        other, again, kept = {'id': 'b', 'account': 'two', 'request': 'GET /api/x', 'status': 200, 'lacks': 'k'}, {'id': 'r', 'restart': True}, {'id': 'c', 'request': 'GET /api/x', 'status': 200, 'has': 'k'}
        self.assertEqual(T.play_problems('service/python-app', [saved, other, again, kept]), [])
        shared = {'id': 'b', 'account': 'two', 'request': 'GET /api/x', 'status': 200, 'has': 'k'}
        self.assertEqual(T.play_problems('service/python-app', [saved, shared, again, kept]), [])  # a board without accounts
        for bad, said in (([saved, again, kept], 'second account'), ([saved, {**other, 'account': 'one'}, again, kept], 'second account'),
                          ([saved, {k: v for k, v in other.items() if k != 'lacks'}, again, kept], 'second account'), ([saved, other, kept], 'restart'), ([saved, other, kept, again], 'restart'), ([{**saved, 'request': 'POST /etc/passwd'}, other, again, kept], 'write'),
                          ([{**saved, 'status': 500}, other, again, kept], 'write'), ([saved, saved, other, again, kept], 'unique'), ({}, 'list')):
            self.assertRegex(' '.join(T.play_problems('service/python-app', bad)), said)

    @unittest.skipUnless(ready('chromium'), 'Chromium is not installed')
    def test_a_drawing_reaches_the_evaluator_as_a_picture(self):
        with tempfile.TemporaryDirectory() as scratch:
            out = T.examine('drawings', {'plan.svg': SVG, 'logo.svg': SVG}, {}, scratch)
            self.assertEqual((out['status'], out['errors'], [Path(p).name for p in out['pictures']]), ('completed', {}, ['logo.png', 'plan.png']), out)
            self.assertGreater(Path(out['pictures'][0]).stat().st_size, 2_000)

    @unittest.skipUnless(ready('chromium'), 'Chromium is not installed')
    def test_the_page_of_a_service_is_used_through_its_real_server(self):
        page = ('<!doctype html><html lang="en"><head><meta name="viewport" content="width=device-width"><title>Notes</title></head><body><h1>Notes</h1><p id="total">0</p>'
                '<button id="add">Add</button><script>const show=async()=>{document.getElementById("total").textContent=(await api("GET","/api/notes")).body.notes.length};'
                'document.getElementById("add").addEventListener("click",async()=>{await api("POST","/api/notes",{text:" "});await api("POST","/api/notes",{text:"New"});show()});show()</script></body></html>')
        org = {'deliverables': [{'id': 's', 'type': 'service/python-app', 'path': 'notes.py', 'depends_on': []}, {'id': 'p', 'type': 'web/html-app', 'path': 'notes.html', 'depends_on': ['s']}]}
        delivered = product_build._assemble(org, {'s': SERVICE + '\n\ndef seed(db, account):\n    db.execute("INSERT INTO notes (account, text) VALUES (?, ?)", (account, "First"))\n', 'p': page})[0]
        self.assertIn("connect-src 'self'", delivered['p']); self.assertNotIn("connect-src 'none'", delivered['p'])
        with tempfile.TemporaryDirectory() as scratch:
            out = T.examine('chromium', {'notes.py': delivered['s'], 'notes.html': delivered['p']}, {'notes.html': [
                {'id': 'add', 'click': '#add', 'target': '#total', 'property': 'text', 'expect': 'increases'}]}, scratch)
        self.assertEqual((out['errors'], out['steps'][0]['passed'], '1 -> 2' in out['steps'][0]['detail']), ({}, True, True), out)
        large = delivered['p'].replace('</body>', f'<!--{"x" * 90_000}--></body>')  # Node broke when nobody read the first answer of this size
        with tempfile.TemporaryDirectory() as scratch:
            out = T.examine('chromium', {'notes.py': delivered['s'], 'notes.html': large}, {'notes.html': [
                {'id': 'add', 'click': '#add', 'target': '#total', 'property': 'text', 'expect': 'increases'}]}, scratch)
        self.assertEqual((out['status'], out['errors'], [s['passed'] for s in out['steps']]), ('completed', {}, [True]), out)

    @unittest.skipUnless(ready('chromium'), 'Chromium is not installed')
    def test_a_page_that_never_asks_its_service_is_found(self):
        page = PAGE.replace('Cesta ficticia', 'Cesta ficticia sin servicio')  # its steps pass, because it keeps everything in memory
        org = {'deliverables': [{'id': 's', 'type': 'service/python-app', 'path': 'notes.py', 'depends_on': []}, {'id': 'p', 'type': 'web/html-app', 'path': 'notes.html', 'depends_on': ['s']}]}
        delivered = product_build._assemble(org, {'s': SERVICE, 'p': page})[0]
        with tempfile.TemporaryDirectory() as scratch:
            out = T.examine('chromium', {'notes.py': delivered['s'], 'notes.html': delivered['p']}, {'notes.html': [
                {'id': 'add', 'click': '#add', 'target': '#total', 'property': 'text', 'expect': 'increases'}]}, scratch)
        self.assertEqual([s['passed'] for s in out['steps']], [True]); self.assertIn('never asked its service notes.py', out['errors']['notes.html'][0])

    @unittest.skipUnless(ready('chromium'), 'Chromium is not installed')
    def test_a_page_that_loads_itself_again_is_judged_by_its_steps(self):
        form = PAGE.replace('<button id="add"', '<form><input name="q" value="1"><button id="send">Send</button></form><button id="again" onclick="location.reload()">Again</button><button id="add"', 1)
        self.assertNotEqual(form, PAGE)
        play = [{'id': 'add', 'click': '#add', 'target': '#total', 'property': 'text', 'expect': 'increases'}, {'id': 'send', 'click': '#send', 'seconds': 0.8, 'target': '#total', 'property': 'text', 'expect': 'same'},
                {'id': 'again', 'click': '#again', 'seconds': 0.8, 'target': '#total', 'property': 'visible', 'expect': 'same'}]
        with tempfile.TemporaryDirectory() as scratch:
            out = T.examine('chromium', {'shop.html': form}, {'shop.html': play}, scratch)
        self.assertEqual((out['status'], [s['passed'] for s in out['steps']]), ('completed', [True, False, True]), out)  # what was added was lost with the form
        self.assertIn('loaded itself again', ' '.join(out['notes']))

    @unittest.skipUnless(ready('chromium'), 'Chromium is not installed')
    def test_a_visitor_that_breaks_is_not_an_error_of_the_page(self):
        with tempfile.TemporaryDirectory() as scratch, tempfile.TemporaryDirectory() as probes:
            for path in T._PROBES.iterdir():
                if path.is_file():
                    (Path(probes) / path.name).write_bytes(path.read_bytes())
            (Path(probes) / 'web_visitor.mjs').write_text('throw new Error("fictional fault of the visitor");\n')
            with patch.object(T, '_PROBES', Path(probes)):
                out = T.examine('chromium', {'shop.html': PAGE}, {'shop.html': []}, scratch)
        self.assertEqual((out['status'], out['errors']), ('failed', {}), out); self.assertIn('nothing is known about shop.html', out['reason'])

    @unittest.skipUnless(ready('openscad', 'display'), 'OpenSCAD is not installed')
    def test_a_model_is_compiled_and_measured(self):
        part = '$vpr = [0, 0, 0]; $vpd = 120; w = 40; difference() { cube([w, 20, 5]); translate([20, 10, -1]) cylinder(d = 6, h = 7, $fn = 32); }'
        out = T.examine('openscad', {'part.scad': part}, {'part.scad': {'x': 40, 'y': 20, 'z': 6}}, self.out)
        self.assertEqual([(s['id'], s['passed']) for s in out['steps']], [('size-x', True), ('size-y', True), ('size-z', False)], out)
        self.assertEqual(out['errors'], {})  # its own camera is not a mistake
        self.assertEqual(out['artifacts'][0]['size_mm'], [40.0, 20.0, 5.0])
        self.assertIn('part.scad', T.examine('openscad', {'part.scad': 'cube([1,2,3);'}, {}, self.out)['errors'])


if __name__ == '__main__':
    unittest.main()
