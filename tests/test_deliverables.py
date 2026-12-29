"""Deliverable contracts over hand-written fictional files; nothing here runs generated code."""
import unittest
from unittest.mock import patch

from aifactory import deliverables
from aifactory.core import LargeWorker

MODULE = '''"""Fictional orbit helper."""
import math


def period(radius):
    """Relative period of a circular orbit."""
    if radius <= 0:
        raise ValueError("radius must be positive")
    return round(math.sqrt(radius ** 3), 3)
'''
TESTS = '''import unittest

import orbit


class OrbitTests(unittest.TestCase):
    def test_unit_radius(self):
        self.assertEqual(orbit.period(1), 1.0)

    def test_rejects_zero(self):
        with self.assertRaises(ValueError):
            orbit.period(0)
'''
JS_MODULE = '''export function total(lines) {
  return lines.reduce((sum, line) => sum + line.price * line.units, 0);
}
'''
JS_TESTS = '''import test from 'node:test';
import assert from 'node:assert/strict';
import { total } from './cart.mjs';

test('adds price by units', () => assert.equal(total([{ price: 2, units: 3 }]), 6));
test('an empty cart costs nothing', () => assert.equal(total([]), 0));
'''
PAGE = '''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Fictional drift game</title><style>canvas { border: 1px solid }</style></head>
<body><h1>Drift</h1><canvas id="view" width="320" height="200"></canvas><p id="score">0</p>
<script>
let score = 0;
document.addEventListener("keydown", (event) => {
  if (event.key === "ArrowUp") { score += 1; document.getElementById("score").textContent = String(score); }
});
</script></body></html>'''
SERVICE = '''SCHEMA = "CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY, account TEXT NOT NULL, text TEXT NOT NULL);"


def handle(db, account, method, path, data):
    if (method, path) == ("GET", "/api/notes"):
        return 200, {"notes": [row["text"] for row in db.execute("SELECT text FROM notes WHERE account=?", (account,))]}
    if (method, path) == ("POST", "/api/notes"):
        if not str(data.get("text", "")).strip():
            return 400, {"error": "Write a text."}
        return 201, {"id": db.execute("INSERT INTO notes (account, text) VALUES (?, ?)", (account, data["text"])).lastrowid}
    return 404, {"error": "Not found."}
'''
SOURCE = '''// Unity 6.3
using System.Collections.Generic;
public sealed class Patrol { readonly List<int> stops = new(); public int Next(int at) { return stops.Count == 0 ? -1 : (at + 1) % stops.Count; } }
'''
SVG = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 60"><title>Fictional plan</title><defs><linearGradient id="g">'
       '<stop offset="0" stop-color="#123"/></linearGradient></defs><rect width="90" height="50" x="5" y="5" fill="url(#g)"/></svg>')
SCAD = '''// Fictional bracket, millimetres
width = 40; hole = 4;
module plate() { difference() { cube([width, 20, 3]); translate([10, 10, -1]) cylinder(h = 5, d = hole); } }
plate();
'''
GODOT = '''config_version=5

[application]
config/name="Fictional drift"
run/main_scene="res://main.tscn"
'''
SCENE = '''[gd_scene load_steps=2 format=3]

[ext_resource type="Script" path="res://ship.gd" id="1"]

[node name="Main" type="Node2D"]

[node name="Ship" type="CharacterBody2D" parent="." groups=["player"]]
script = ExtResource("1")
'''
SHIP = '''extends CharacterBody2D

func _physics_process(delta: float) -> void:
	velocity += Vector2.UP * 300.0 * delta
	move_and_slide()
'''
SHADER = '''shader_type canvas_item;

void fragment() {
	COLOR.a *= 0.5;
}
'''
DXF = '\n'.join(['0', 'SECTION', '2', 'HEADER', '9', '$ACADVER', '1', 'AC1009', '0', 'ENDSEC',
                 '0', 'SECTION', '2', 'ENTITIES', '0', 'LINE', '8', 'WALLS', '10', '0.0', '20', '0.0', '11', '5.5', '21', '0.0',
                 '0', 'ENDSEC', '0', 'EOF']) + '\n'
_CORNERS = ((0, 0, 0), (1, 0, 0), (0, 1, 0), (0, 0, 1))


def facet(points):
    return ('facet normal 0 0 1\n outer loop\n' + ''.join(f'  vertex {x} {y} {z}\n' for x, y, z in points) + ' endloop\nendfacet\n')


STL = 'solid tetra\n' + ''.join(facet([p for p in _CORNERS if p != skipped]) for skipped in _CORNERS) + 'endsolid tetra\n'
DOC = '# Fictional care manual\n\n' + 'Clean the frame with a damp cloth after every ride and check the bolts once a month. ' * 4
VALID = {
    'doc/markdown': DOC, 'data/json': '{"levels": [{"name": "Calm", "speed": 1}]}', 'data/csv': 'part,units\nframe,-2\nbolt,8\n',
    'image/svg': SVG, 'web/html-app': PAGE, 'code/python-module': MODULE, 'code/python-tests': TESTS, 'code/js-module': JS_MODULE,
    'code/js-tests': JS_TESTS, 'service/python-app': SERVICE, 'code/source': SOURCE, 'godot/project': GODOT, 'godot/scene': SCENE, 'godot/script': SHIP, 'godot/shader': SHADER, 'cad/openscad': SCAD, 'cad/dxf': DXF, 'model/stl-ascii': STL}
SIBLINGS = {'orbit.py': MODULE, 'cart.mjs': JS_MODULE}


class DeliverableTests(unittest.TestCase):
    def refuse(self, kind, text, expected, siblings=SIBLINGS):
        problems = deliverables.check(kind, text, siblings=siblings)
        self.assertRegex(' '.join(problems), expected, text[:200])

    def test_every_type_accepts_a_correct_file_and_declares_its_contract(self):
        self.assertEqual(set(VALID), set(deliverables.TYPES))
        for kind, text in VALID.items():
            self.assertEqual(deliverables.check(kind, text, siblings=SIBLINGS), [], kind)
            self.assertEqual(deliverables.check(kind, text), [], kind)
            spec = deliverables.TYPES[kind]
            self.assertTrue({'extensions', 'max_bytes', 'rules', 'runner', 'level'} <= spec.keys())
            self.assertIn(spec['level'], deliverables.LEVELS)
            self.assertIn(spec['runner'], (None, 'python', 'node'))
            self.assertLess(len(spec['rules'].encode()), 700)

    def test_common_limits_apply_to_every_type(self):
        for kind, spec in deliverables.TYPES.items():
            self.refuse(kind, ' ', 'empty')
            self.refuse(kind, 'x' * (min(64_000, spec['rich_bytes'] * 8 // 5) + 1 if 'rich_bytes' in spec else spec['max_bytes'] + 1), 'limit')
            self.refuse(kind, VALID[kind] + '\napi_key = "abcdef123456"', 'credential')
            self.refuse(kind, VALID[kind] + '\x00', 'control')
        self.refuse('model/blend', 'x', 'Unknown deliverable type')
        self.assertTrue(deliverables.check(None, 'x'))

    def test_documents_and_data(self):
        self.refuse('doc/markdown', 'word ' * 60, 'heading')
        self.refuse('doc/markdown', DOC + ' TODO', 'placeholder')
        self.refuse('doc/markdown', DOC + ' https://example.org/x', 'URL')
        self.refuse('doc/markdown', DOC + '<script>x</script>', 'active HTML')
        for bad in ('{"a": 1, "a": 2}', '{"a": NaN}', '{}', '[1,]', '3'):
            self.refuse('data/json', bad, 'JSON')
        self.refuse('data/csv', 'a,b\n1\n', 'columns')
        self.refuse('data/csv', 'a,a\n1,2\n', 'unique')
        self.refuse('data/csv', 'a,b\n1,=SUM(A1)\n', 'must not start')

    def test_code_in_a_document_is_shown_and_other_html_is_refused(self):
        self.assertEqual(deliverables.check('doc/markdown', DOC + '\n\n```csharp\nvar near = new List<Guard>();\n```\n'), [])
        self.refuse('doc/markdown', DOC + '\n\n```csharp\nnever closed <b>x</b>\n', 'HTML')

    def test_a_service_keeps_customers_apart_and_builds_no_sql(self):
        for old, new, said in (('account TEXT NOT NULL, ', '', 'account column'), ('IF NOT EXISTS ', '', 'SCHEMA'), ('(db, account, method, path, data)', '(request)', 'handle'),
                               ('"SELECT text FROM notes WHERE account=?", (account,)', 'f"SELECT text FROM notes WHERE account={account}"', 'SQL from pieces'),
                               ('"SELECT text FROM notes WHERE account=?", (account,)', '"SELECT text FROM notes WHERE account=" + account', 'SQL from pieces'),
                               ('    return 404', '    import os\n    return 404', 'Import not allowed'), ('    return 404', '    import sqlite3\n    sqlite3.connect("x")\n    return 404', 'connection you receive'),
                               ('    return 404', '    open("x")\n    return 404', 'open'),
                               ('    return 404', '    run = db.execute\n    return 404', 'another name'), ('    return 404', '    match db:\n        case object(execute=e): pass\n    return 404', 'patterns'),
                               ('WHERE account=?", (account,)', '-- account", ()', 'which account'), ('    if (method, path) == ("GET"', '    SCHEMA = path\n    db.execute(SCHEMA)\n    if (method, path) == ("GET"', 'SQL from pieces'),
                               ('SCHEMA =', 'from re import __builtins__ as b\nSCHEMA =', '__builtins__'), ('SCHEMA =', 'from sqlite3 import connect\nSCHEMA =', 'connect'),
                               ('WHERE account=?", (account,)', '", ()', 'which account')):
            self.assertIn(old, SERVICE); self.refuse('service/python-app', SERVICE.replace(old, new), said)

    def test_no_module_hands_over_the_interpreter(self):
        for line in ('from re import __builtins__ as b', 'from json import _default_encoder', 'from collections import _sys', 'from re import nothing_like_this'):
            self.refuse('code/python-module', MODULE.replace('import math', f'import math\n{line}'), 'Import not allowed')
        self.assertEqual(deliverables.check('code/python-module', MODULE.replace('import math', 'import math\nfrom collections.abc import Iterable\nfrom datetime import date')), [])
        self.assertTrue(deliverables.check_path('service/python-app', 'serve.py'))

    def test_source_of_an_unconnected_language_is_complete_and_never_called_working(self):
        for bad in (SOURCE.rstrip('}\n'), SOURCE + '// TODO finish', SOURCE.replace('return stops', 'throw new NotImplementedException(); return stops'), 'A description of the class'):
            self.assertTrue(deliverables.check('code/source', bad), bad)
        self.assertEqual(deliverables.TYPES['code/source']['level'], 'static-valid'); self.assertIn('neither compiled nor run', deliverables.available('code/source')[1])

    def test_svg_is_inert_and_self_contained(self):
        self.refuse('image/svg', SVG[:-6], 'well-formed')
        self.refuse('image/svg', '<!DOCTYPE svg [<!ENTITY a "b">]>' + SVG, 'DOCTYPE')
        self.refuse('image/svg', SVG.replace('<rect', '<script>x</script><rect'), 'script')
        self.refuse('image/svg', SVG.replace('<rect', '<rect onclick="x()"'), 'event attribute')
        self.refuse('image/svg', SVG.replace('<rect', '<image href="https://example.org/a.png"/><rect'), 'internal')
        self.refuse('image/svg', SVG.replace('<rect', '<image href="photo.png"/><rect'), 'internal')
        self.refuse('image/svg', SVG.replace('url(#g)', 'url(other.svg#g)'), 'internal #id')
        self.refuse('image/svg', SVG.replace(' viewBox="0 0 100 60"', ''), 'viewBox')
        self.refuse('image/svg', '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1 1"><title>x</title></svg>', 'visible shape')

    def test_html_app_is_self_contained_and_interactive(self):
        self.refuse('web/html-app', PAGE.replace('<style>', '<script src="https://cdn.example/x.js"></script><style>'), 'external URL')
        self.refuse('web/html-app', PAGE.replace('<style>', '<script src="game.js"></script><style>'), 'src must be')
        self.refuse('web/html-app', PAGE.replace('<style>', '<link rel="stylesheet" href="x.css"><style>'), '<link>')
        self.refuse('web/html-app', PAGE.replace('score += 1', 'score = eval("1")'), 'eval')
        self.refuse('web/html-app', PAGE.replace('score += 1', 'fetch("/api")'), 'network')
        self.refuse('web/html-app', PAGE.replace('canvas {', '@import "x.css"; canvas {'), 'CSS')
        self.refuse('web/html-app', PAGE.replace('<h1>', '<a href="javascript:x()">x</a><h1>'), 'internal')
        self.refuse('web/html-app', PAGE.replace('document.addEventListener("keydown", (event)', 'const never = ((event)'), 'reacts to user input')
        self.refuse('web/html-app', PAGE.replace('</body></html>', ''), 'complete')
        self.refuse('web/html-app', PAGE.replace(' lang="en"', ''), 'lang')
        self.refuse('web/html-app', PAGE.replace('<script>', '<script type="module">'), 'classic')
        self.assertEqual(len(deliverables.inline_scripts(PAGE)), 1)
        drawing = PAGE.replace('let score', 'const ns = "http://www.w3.org/2000/svg"; let score')
        self.assertEqual(deliverables.check('web/html-app', drawing), [])

    def test_python_files_are_pure_and_tests_reference_their_subject(self):
        self.refuse('code/python-module', 'def broken(:', 'syntax')
        self.refuse('code/python-module', 'x = 1', 'public function')
        for bad in ('import os\n', 'from subprocess import run\n', 'import missing\n', 'from . import orbit\n'):
            self.refuse('code/python-module', bad + MODULE, '[Ii]mport')
        self.refuse('code/python-module', MODULE + '\nVALUE = eval("1")\n', 'eval')
        self.refuse('code/python-module', MODULE + '\nVALUE = [].__class__\n', 'Dunder')
        self.refuse('code/python-module', MODULE + '\nVALUE = __builtins__\n', 'Name not allowed')
        self.assertEqual(deliverables.check('code/python-module', MODULE + '\ndef keep(input):\n    return input\n'), [])
        self.refuse('code/python-tests', TESTS.replace('import orbit', 'orbit = None'), 'module under test')
        self.refuse('code/python-tests', TESTS.replace('orbit.period(1)', '1.0').replace('orbit.period(0)', 'raise ValueError'), 'module under test')
        self.refuse('code/python-tests', TESTS.replace('self.assertEqual(', 'print('), 'assert')
        self.refuse('code/python-tests', TESTS.replace('def test_', 'def check_'), 'test_ methods')
        self.refuse('code/python-tests', TESTS.replace('orbit.period(1)', 'orbit.speed(1)'), 'does not define speed')
        self.refuse('code/python-tests', TESTS, 'Import not allowed: orbit', {'other.py': MODULE})

    def test_js_files_are_pure_and_tests_reference_their_subject(self):
        self.refuse('code/js-module', 'const x = 1;', 'Export')
        self.refuse('code/js-module', "import fs from 'node:fs';\n" + JS_MODULE, 'Import not allowed')
        self.refuse('code/js-module', "import { a } from './ghost.mjs';\n" + JS_MODULE, 'does not match')
        self.refuse('code/js-module', JS_MODULE + 'process.exit(0);', 'process')
        self.refuse('code/js-module', JS_MODULE + 'new Function("x")();', 'constructor')
        self.refuse('code/js-tests', JS_TESTS.replace("import { total } from './cart.mjs';", 'const total = () => 6;'), 'module under test')
        self.refuse('code/js-tests', JS_TESTS.replace('total([{ price: 2, units: 3 }])', '6').replace('total([])', '0'), 'module under test')
        self.refuse('code/js-tests', JS_TESTS.replace('assert.equal(', 'String('), 'node:assert')
        self.refuse('code/js-tests', JS_TESTS + "\nimport('./cart.mjs');", 'dynamic import')

    def test_cad_and_model_files_are_complete(self):
        self.refuse('cad/openscad', SCAD.replace('plate();', 'plate('), 'balanced')
        self.refuse('cad/openscad', 'include <other.scad>\n' + SCAD, 'include')
        self.refuse('cad/openscad', 'x = 1;', 'solid')
        self.assertEqual(deliverables.check('cad/openscad', SCAD + 'echo("closing ) in text"); // and ( here\n'), [])
        self.refuse('cad/dxf', DXF + '0\n', 'even')
        self.refuse('cad/dxf', DXF.replace('5.5', 'wide'), 'finite number')
        self.refuse('cad/dxf', DXF.replace('5.5', 'nan'), 'finite number')
        self.refuse('cad/dxf', DXF.replace('0\nEOF\n', ''), 'EOF')
        self.refuse('cad/dxf', DXF.replace('HEADER', 'TABLES'), 'HEADER')
        self.refuse('cad/dxf', DXF.replace('0\nENDSEC\n0\nEOF', '0\nEOF'), 'Close section')
        self.refuse('model/stl-ascii', STL.replace('endsolid tetra\n', ''), 'complete')
        self.refuse('model/stl-ascii', STL.replace(' endloop\n', '', 1), 'seven lines')
        self.refuse('model/stl-ascii', STL.replace('vertex 1 0 0', 'vertex inf 0 0', 1), 'finite')
        self.refuse('model/stl-ascii', STL.replace('vertex 1 0 0', 'vertex 0 0 1'), 'degenerate')

    def test_paths_are_flat_names_that_fit_the_type(self):
        for kind, path in (('doc/markdown', 'care-manual.md'), ('code/python-module', 'orbit.py'), ('code/python-tests', 'test_orbit.py'),
                           ('code/js-module', 'cart.mjs'), ('code/js-tests', 'cart.test.mjs'), ('model/stl-ascii', 'bracket.stl')):
            self.assertEqual(deliverables.check_path(kind, path), [], path)
        for kind, path in (('doc/markdown', '../x.md'), ('doc/markdown', 'a/b.md'), ('doc/markdown', 'x.html'), ('doc/markdown', None),
                           ('data/json', 'tokens.json'), ('code/python-module', 'json.py'), ('code/python-module', 'test_x.py'),
                           ('code/python-tests', 'orbit.py'), ('code/js-module', 'cart.test.mjs'), ('code/js-tests', 'cart.mjs'),
                           ('code/python-module', '_run_python.py'), ('model/blend', 'x.blend')):
            self.assertTrue(deliverables.check_path(kind, path), path)

    def test_missing_tools_are_limitations_never_faked(self):
        ok, limitation = deliverables.available('model/blend')
        self.assertFalse(ok); self.assertIn('not integrated', limitation)
        self.assertEqual(deliverables.available('code/python-tests'), (True, None))
        for state, word in (('absent', 'absent'), ('blocked', 'blocked'), ('installable', 'hr tool install openscad')):
            with patch('aifactory.toolchains.status', return_value={'state': state}):
                ok, limitation = deliverables.available('cad/openscad')
                self.assertFalse(ok); self.assertIn(word, limitation); self.assertIn('only checked statically', limitation)
        with patch('aifactory.toolchains.status', return_value={'state': 'ready'}):
            self.assertEqual(deliverables.available('cad/openscad'), (True, None))
        with patch('aifactory.broker.sandbox_run.find_node', return_value=None):
            ok, limitation = deliverables.available('code/js-tests')
            self.assertFalse(ok); self.assertIn('Node', limitation)
            ok, limitation = deliverables.available('web/html-app')
            self.assertFalse(ok); self.assertIn('Node', limitation); self.assertIn('only checked statically', limitation)

    def test_a_good_file_slightly_over_its_size_is_kept_and_the_small_worker_keeps_its_limits(self):
        from aifactory.adapters.claude_cli import ClaudeWorker
        from aifactory.profiles import StrataWorker
        for kind, spec in deliverables.TYPES.items():
            self.assertEqual(deliverables.limit(kind, StrataWorker), min(6_000, spec['max_bytes']), kind)
            self.assertEqual(deliverables.ceiling(kind, StrataWorker), deliverables.limit(kind, StrataWorker), kind)
            self.assertLessEqual(deliverables.limit(kind, ClaudeWorker), deliverables.ceiling(kind, ClaudeWorker))
            self.assertLessEqual(deliverables.ceiling(kind, ClaudeWorker), ClaudeWorker.file_limit)
        self.assertEqual((deliverables.limit('godot/script', ClaudeWorker), deliverables.ceiling('godot/script', ClaudeWorker)), (20_000, 32_000))

    def test_a_generated_game_cannot_reach_the_system_the_network_or_the_probe(self):
        for line in ('var o = OS', 'OS.execute("ls", [])', 'var o := OS\n\to.get_cmdline_user_args()', 'FileAccess.get_file_as_string("/proc/self/cmdline")',
                     'var f = FileAccess', 'FileAccess.open("/out/x.png", FileAccess.WRITE)', 'FileAccess.open(path, FileAccess.READ)', 'HTTPRequest.new()',
                     'load("res://_factory_probe.gd")', 'var e = Expression.new()', 'var s = GDScript.new()', 'print("/proc/self/environ")', 'DirAccess.open("user://")',
                     "var a := '#'; var k = OS.read_string_from_stdin(256)", "var a := \"'\" ; OS.kill(1) # '", "var a := '''#''' ; HTTPRequest.new()"):
            self.refuse('godot/script', SHIP + f'\nfunc x() -> void:\n\t{line}\n', 'Remove|Open files|Write the path')
        for line in ('if OS.has_feature("mobile"): pass', 'var f := FileAccess.open("user://save.dat", FileAccess.WRITE)', 'print("50 / 50 out / of")'):
            self.assertEqual(deliverables.check('godot/script', SHIP + f'\nfunc x() -> void:\n\t{line}\n'), [], line)

    def test_the_spanish_word_todo_is_not_a_placeholder(self):
        spanish = '# Manual ficticio\n\n' + 'Comprueba que todo el conjunto gira sin rozar y revisa sobre todo los tornillos. ' * 4
        self.assertEqual(deliverables.check('doc/markdown', spanish), [])
        self.refuse('doc/markdown', spanish + '\nTODO: medir', 'placeholder.*TODO: medir')
        self.refuse('doc/markdown', spanish + ' Lorem Ipsum', 'placeholder')

    def test_ordinary_words_are_not_mistaken_for_urls_or_node(self):
        self.assertEqual(deliverables.check('doc/markdown', DOC + '\n\n**File:** crank.scad\n\n| Source file: |\n'), [])
        self.assertEqual(deliverables.check('image/svg', SVG.replace('</svg>', '<text x="1" y="9">File: A-01</text></svg>')), [])
        self.assertEqual(deliverables.check('web/html-app', PAGE.replace('let score', 'const pos = { file: 3, rank: 4 }; let score')), [])
        module = '// Returns the next step of the brewing process.\nconst note = "process.require(globalThis)";\n' + JS_MODULE
        self.assertEqual(deliverables.check('code/js-module', module), [])
        self.assertEqual(deliverables.check('code/js-module', 'export function run(process) { return process.steps; }\n'), [])
        self.assertEqual(deliverables.check('code/js-module', 'export const n = (kit) => kit.process.length;\n'), [])
        class_module = 'export class Cart {\n  constructor(lines) { this.lines = lines; }\n}\n'
        self.assertEqual(deliverables.check('code/js-module', class_module), [])
        named = JS_TESTS.replace("import assert from 'node:assert/strict';", "import { equal } from 'node:assert/strict';")
        self.assertEqual(deliverables.check('code/js-tests', named.replace('assert.equal(', 'equal('), siblings=SIBLINGS), [])

    def test_python_cannot_reach_the_system_through_an_allowed_module(self):
        for bad in ('random._os.system("x")', 'json.codecs.open("x")', 'enum.bltns.open("x")', 'dataclasses.sys.modules',
                    'string.Formatter().get_field("0", [1], {})', 'operator.attrgetter("sys")(dataclasses)',
                    'typing.get_type_hints(period)', 'm = dataclasses', 'json.dumps = str', 'x = period.__globals__',
                    'from dataclasses import sys', 'match dataclasses:\n    case object(sys=s):\n        pass',
                    'x = (n for n in [1]).gi_frame'):
            imports = 'import dataclasses, enum, json, math, operator, random, string, typing\n'
            self.assertTrue(deliverables.check('code/python-module', imports + MODULE + f'\n{bad}\n'), bad)
        own = 'import math\n\n\nclass Box:\n    def __init__(self):\n        self._items = []\n        self.count = math.pi\n'
        self.assertEqual(deliverables.check('code/python-module', own), [])
        self.refuse('code/python-module', 'import test_orbit\n' + MODULE, 'test', {'test_orbit.py': TESTS, 'orbit.py': MODULE})

    def test_python_tests_cannot_be_made_to_pass_by_construction(self):
        marked = TESTS.replace('    def test_unit', '    @unittest.expectedFailure\n    def test_unit')
        self.refuse('code/python-tests', marked, 'expectedFailure')
        self.refuse('code/python-tests', TESTS.replace('    def test_unit', '    @unittest.skip("x")\n    def test_unit'), 'skip')
        self.refuse('code/python-tests', TESTS + '\n    def assertEqual(self, *values):\n        pass\n', 'assertEqual')
        self.refuse('code/python-tests', TESTS + '\n\ndef load_tests(*values):\n    return None\n', 'load_tests')
        self.refuse('code/python-tests', 'from unittest import mock\n' + TESTS, 'mock')

    def test_javascript_cannot_build_code_or_reach_the_runtime(self):
        for bad in ("(() => {}).constructor('return 1')()", 'const F = Function; F("x")', 'const { constructor: f } = () => 1;',
                    'Reflect.get(total, "x")', 'total.__proto__', 'const g = global;', 'pro\\u0063ess.exit(0)',
                    'const s = `${process.exit(0)}`;'):
            self.refuse('code/js-module', JS_MODULE + bad, 'Remove|Do not')

    def test_markup_cannot_fetch_from_the_network(self):
        for bad in ('<set attributeName="href" to="//tracker.example/p.png"/>',
                    '<set attributeName="href" to="&#106;avascript:alert(1)"/>',
                    '<style>a { background: image-set("//tracker.example/p.png" 1x) }</style>',
                    '<rect style="background:u\\72l(x)"/>'):
            self.assertTrue(deliverables.check('image/svg', SVG.replace('<rect', bad + '<rect', 1)), bad)
        for bad in ('![logo](//tracker.example/p.png)', '<img src=x onerror="alert(1)">', '[a]: &#47;&#47;tracker.example/x'):
            self.assertTrue(deliverables.check('doc/markdown', DOC + '\n' + bad), bad)
        self.assertEqual(deliverables.check('doc/markdown', DOC + '\nUse `<name>` where 2 < 3.'), [])
        own = PAGE.replace('<head>', '<head><meta http-equiv="Content-Security-Policy" content="default-src *">')
        self.refuse('web/html-app', own, 'Content-Security-Policy')
        sealed = deliverables.seal(PAGE)
        self.assertTrue(sealed.startswith('<!doctype html><meta http-equiv="Content-Security-Policy"'))
        self.assertIn("connect-src 'none'", sealed)

    def test_empty_or_broken_technical_files_are_refused(self):
        head = DXF.split('0\nLINE')[0]
        self.refuse('cad/dxf', head + '0\nLINE\n8\nWALLS\n0\nENDSEC\n0\nEOF\n', 'LINE')
        self.refuse('cad/dxf', head + '0\nBANANA\n0\nENDSEC\n0\nEOF\n', 'LINE, CIRCLE')
        same = 'solid tetra\n' + facet(_CORNERS[:3]) * 4 + 'endsolid tetra\n'
        self.refuse('model/stl-ascii', same, 'repeats')
        for kind in ('doc/markdown', 'data/json', 'data/csv'):
            self.assertIn('not verified', deliverables.available(kind)[1])

    def test_helpers_and_labels_are_ordinary_but_only_real_assertions_count(self):
        self.assertEqual(deliverables.check('image/svg', SVG.replace('<rect', '<g aria-label="Transcript: A"/><rect', 1)), [])
        helper = TESTS.replace('    def test_unit', '    def assertUnit(self, value):\n        self.assertEqual(value, 1.0)\n\n'
                               '    def test_unit').replace('self.assertEqual(orbit', 'self.assertUnit(orbit').replace(
                                   ', 1.0)\n\n    def test_rejects', ')\n        self.assertions = 1\n\n    def test_rejects')
        self.assertEqual(deliverables.check('code/python-tests', helper, siblings=SIBLINGS), [])
        empty = helper.replace('        self.assertEqual(value, 1.0)', '        pass')
        self.refuse('code/python-tests', empty, 'at least one self.assert')
        self.refuse('code/python-tests', TESTS.replace('(1), 1.0)', '(1), 1.0)\n        self.assertEqual = print'), 'assertEqual')

    def test_a_new_type_needs_only_one_entry(self):
        spec = {'extensions': ('.txt',), 'max_bytes': 100, 'runner': None, 'level': 'static-valid', 'rules': 'Write a poem.',
                'check': lambda text, siblings: [] if '\n' in text else ['Write at least two lines.']}
        with patch.dict(deliverables.TYPES, {'text/poem': spec}):
            self.assertEqual(deliverables.check('text/poem', 'one\ntwo'), [])
            self.assertEqual(deliverables.check('text/poem', 'one'), ['Write at least two lines.'])
            self.assertEqual(deliverables.check_path('text/poem', 'ode.txt'), [])
            self.assertIn('text/poem', deliverables.catalog())


class SizeTests(unittest.TestCase):
    def test_what_a_larger_worker_may_write_is_what_the_check_accepts(self):
        for kind, spec in deliverables.TYPES.items():  # a file a little longer than asked is kept, whatever its kind
            if kind != 'model/stl-ascii':  # nobody writes one by hand: OpenSCAD makes it
                most = min(LargeWorker.file_limit, spec['rich_bytes'] * 8 // 5) if 'rich_bytes' in spec else spec['max_bytes']
                self.assertEqual(deliverables.ceiling(kind, LargeWorker), most, kind)
        self.assertEqual(deliverables.check('doc/markdown', DOC + '\nMore fictional text. ' * 780), [])  # 16,155 bytes were refused once


class LocalAddressTests(unittest.TestCase):
    def test_a_guide_may_name_the_address_of_this_machine_and_no_other(self):
        text = '# Guide\n\n' + 'word ' * 50
        self.assertEqual(deliverables.check('doc/markdown', text + 'Open http://127.0.0.1:8000/?account=demo-a or http://localhost/ here.'), [])
        for bad in ('http://127.0.0.1.example.org/', 'https://example.org/', 'http://localhost.example.org'):
            self.assertIn('Remove URLs', ' '.join(deliverables.check('doc/markdown', text + bad)), bad)


if __name__ == '__main__':
    unittest.main()
