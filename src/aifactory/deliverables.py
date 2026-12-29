"""Deliverable contracts: what a generated file must satisfy, how it is checked and how far that proves it.

A type is one entry of TYPES plus its structure check; nothing else in the harness lists types. Checks here
are static admission only. `level` is the highest level the type can reach on this harness and is never
granted here: `functionally-verified` needs an isolated run (product_build).
"""

import ast
import csv
import html
from html.parser import HTMLParser
import importlib
import io
import json
import math
import re
import sys
import types
import unittest
from xml.etree import ElementTree

from .authorization import AuthorizationError, contains_secret, path_parts
from .checkpoints import _unique
from .core import LargeWorker

LEVELS = ('generated', 'static-valid', 'functionally-verified')
_SVG = 'http://www.w3.org/2000/svg'
_URL = re.compile(r'\b(?:https?|wss?|ftp|file):/|javascript:', re.I)  # a slash: "File:" is an ordinary label
_NUMBER = re.compile(r'[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?\Z')
_PLACEHOLDER = re.compile(r'\b(?:TODO|TBD|FIXME)\b|(?i:lorem ipsum)')  # "todo" is an ordinary Spanish word
_IMPORTS = frozenset({'re', 'math', 'datetime', 'collections', 'itertools', 'functools', 'statistics', 'unicodedata',
                      'decimal', 'fractions', 'typing', 'dataclasses', 'json', 'enum', 'random', 'string', 'textwrap',
                      'heapq', 'bisect', 'operator', 'copy', 'abc'})
_JS_FORBIDDEN = (
    (r'\beval\s*\(', 'eval'), (r'\bFunction\s*\(|\[\s*[\'"`]constructor|\.\s*constructor\b', 'the Function constructor'),
    (r'\bimport\s*\(|\bimportScripts\b', 'dynamic import'), (r'\bdocument\s*\.\s*write', 'document.write'),
    (r'\b(?:fetch\s*\(|XMLHttpRequest\b|WebSocket\b|EventSource\b|RTCPeerConnection\b|sendBeacon\b)', 'network access'))
_JS_IMPORT = re.compile(r'''\b(?:import|export)\b[^;'"()]*?\bfrom\s*['"]([^'"]+)['"]|\bimport\s*['"]([^'"]+)['"]''')
# Module and test files also run here, so these are refused in their code (comments and strings removed).
_JS_REFLECTION = (
    (r'(?<![\w$])Function(?![\w$])', 'the Function constructor'), (r'(?<![\w$])constructor\s*[:,}=]', 'constructor access'),
    (r'(?<![\w$])Reflect(?![\w$])', 'Reflect'), (r'__proto__|getPrototypeOf|getOwnPropertyDescriptor', 'prototype access'),
    (r'(?<![\w$.])global(?![\w$])(?!\s*:)', 'global'), (r'\\u', 'unicode escapes in code'))
_JS_TOKEN = re.compile(r'''//[^\n]*|/\*.*?\*/|'(?:\\.|[^'\\\n])*'|"(?:\\.|[^"\\\n])*"|`(?:\\.|[^`\\])*`'''
                       r'''|(?<=[=(,:;!&|?{}\[\n])[ \t]*/(?![/*])(?:\\.|\[(?:\\.|[^\]\\\n])*\]|[^/\\\n\[])+/''', re.S)
_JS_PARAMETERS = re.compile(r'\bfunction\b[^()]*\(([^()]*)\)|\(([^()]*)\)\s*=>|(?<![\w$.])([A-Za-z_$][\w$]*)\s*=>'
                            r'|(?<![\w$])(?!(?:if|while|for|switch)\b)[A-Za-z_$][\w$]*\s*\(([^()]*)\)\s*\{')
# What a page may do at run time; Python adds it as the first element of the head, so the page cannot relax it.
CSP = ("default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; media-src data:; "
       "font-src data:; connect-src 'none'; form-action 'none'; base-uri 'none'")
# Names that lead from an ordinary object to the interpreter.
_PY_ATTRS = frozenset({
    'sys', 'os', 'codecs', 'builtins', 'bltns', 'subprocess', 'importlib', 'mock', '_os', '_sys', '_random', '_sre', '_string',
    'attrgetter', 'methodcaller', 'Formatter', 'get_field', 'vformat', 'get_type_hints', 'ForwardRef', 'evaluate_forward_ref',
    'singledispatch', 'singledispatchmethod', 'tb_frame', 'tb_next', 'f_back', 'f_globals', 'f_locals', 'f_builtins',
    'gi_frame', 'cr_frame', 'ag_frame'})
# All that a service needs of sqlite3: it receives an open connection.
_SQLITE_NAMES = frozenset({'Row', 'Error', 'DatabaseError', 'IntegrityError', 'OperationalError', 'ProgrammingError', 'DataError'})
_SQLITE_FILES = frozenset({'connect', 'backup', 'load_extension', 'enable_load_extension', 'set_authorizer', 'deserialize', 'serialize', 'blobopen'})
_PY_OVERRIDES = frozenset({'run', 'debug', 'fail', 'defaultTestResult', 'load_tests', '__call__'})


# --- structure checks: (text, siblings) -> problems ---------------------------------------------------------

def _markdown(text, siblings):
    problems = []
    if not re.search(r'^#{1,3} \S', text, re.M):
        problems.append('Add at least one markdown heading.')
    if len(text.split()) < 40:
        problems.append('The document is too short to be useful: write at least 40 words.')
    found = _PLACEHOLDER.search(text)
    if found:
        line = text[text.rfind('\n', 0, found.start()) + 1:].split('\n', 1)[0].strip()
        problems.append(f'Replace every placeholder (TODO, TBD, lorem ipsum) with real content; found in: "{line[:80]}".')
    decoded = html.unescape(text)
    # The address of this very machine is how a guide says where to open a local sample: it leads nowhere else.
    if _URL.search(re.sub(r'\bhttps?://(?:127\.0\.0\.1|localhost)(?::\d{1,5})?(?![\w.-]*[\w-])', ' ', decoded, flags=re.I)):
        problems.append('Remove URLs: name the source title or ID instead.')
    if re.search(r'(?:\]\(|\]:)\s*<?\s*//', decoded):
        problems.append('Remove protocol-relative links (//host).')
    tag = re.search(r'<\s*(?:script|iframe|object|embed)\b|<!--|</?[A-Za-z][A-Za-z0-9-]*(?:\s[^<>]*)?/?>',
                    re.sub(r'(?ms)^```.*?^```[ \t]*$|`[^`\n]*`', ' ', text))  # code is shown, never interpreted
    if tag:
        problems.append(f'Remove active HTML and every other HTML tag (found {tag[0][:40]}): write plain markdown, and put '
                        'literal <names> in backticks or code fences.')
    return problems


def _constant(_):
    raise ValueError('NaN and Infinity are not JSON')


def _json(text, siblings):
    try:
        value = json.loads(text, object_pairs_hook=_unique, parse_constant=_constant)
    except (ValueError, RecursionError) as error:
        return [f'Invalid JSON: {error}.']
    return [] if isinstance(value, (dict, list)) and value else ['Use a non-empty JSON object or array at the top level.']


def _csv(text, siblings):
    try:
        rows = [row for row in csv.reader(io.StringIO(text), strict=True) if row]
    except csv.Error as error:
        return [f'Invalid CSV: {error}.']
    if len(rows) < 2:
        return ['Write a header row and at least one data row, comma separated.']
    head, problems = [cell.strip() for cell in rows[0]], []
    if len(head) < 2 or not all(head) or len(set(head)) != len(head):
        problems.append('The header needs at least two unique, non-empty column names.')
    bad = [n for n, row in enumerate(rows, 1) if len(row) != len(head)]
    if bad:
        problems.append(f'Every row needs {len(head)} columns; check row {bad[0]}.')
    # A spreadsheet would execute these cells as formulas.
    if any(cell[:1] in ('=', '@', '+', '-') and not _NUMBER.match(cell.strip()) for row in rows for cell in map(str.strip, row)):
        problems.append('Cells must not start with =, @, + or - unless they are plain numbers.')
    return problems


def _svg(text, siblings):
    if re.search(r'<!(?:DOCTYPE|ENTITY)', text, re.I) or re.search(r'<\?(?!xml\s)', text):
        return ['Remove DOCTYPE, entities and processing instructions.']
    try:
        root = ElementTree.fromstring(text)
    except (ElementTree.ParseError, ValueError) as error:
        return [f'The SVG is not well-formed XML: {error}.']
    problems = []
    if root.tag != f'{{{_SVG}}}svg':
        problems.append(f'The root must be <svg xmlns="{_SVG}">.')
    if not re.fullmatch(r'\s*[-+.\deE]+(?:[\s,]+[-+.\deE]+){3}\s*', root.get('viewBox', '')):
        problems.append('Add a viewBox with four numbers.')
    names = set()
    for node in root.iter():
        name = str(node.tag).rpartition('}')[2]
        names.add(name)
        if name in ('script', 'foreignObject', 'iframe', 'object', 'embed', 'handler'):
            problems.append(f'Remove the <{name}> element.')
        for key, value in node.attrib.items():
            key = key.rpartition('}')[2].lower()
            if key.startswith('on'):
                problems.append(f'Remove the event attribute {key}.')
            elif key in ('href', 'src') and not value.startswith('#'):
                problems.append('References must be internal (#id); remove external links and images.')
        if name in ('set', 'animate', 'animateTransform', 'animateMotion') and re.search(
                r'href|^\s*on', node.get('attributeName', ''), re.I):
            problems.append(f'Remove the <{name}> that changes a link or an event.')
        for value in node.attrib.values():  # entities are decoded here
            compact = re.sub(r'[\x00-\x20]', '', value.lower())
            if '//' in compact or re.search(r'(?:java|vb)script:', compact) or '\\' in value:
                problems.append('Attribute values may not hold external references, scripts or backslash escapes.')
        css = (node.text or '') if name == 'style' else node.get('style', '')
        if '//' in css or '\\' in css or re.search(r'image-set\s*\(', css, re.I):
            problems.append('CSS may not hold external references, image-set or backslash escapes.')
        if '@import' in css or any(not m.startswith('#') for m in _css_urls(' '.join([css, *node.attrib.values()]))):
            problems.append('url() may only reference an internal #id.')
    if not names & {'path', 'rect', 'circle', 'ellipse', 'line', 'polyline', 'polygon', 'text'}:
        problems.append('Draw at least one visible shape or text.')
    if _URL.search(text.replace(_SVG, '').replace('http://www.w3.org/1999/xlink', '')):
        problems.append('Remove external URLs.')
    return problems


def _css_urls(css):
    return [m.strip(' \'"') for m in re.findall(r'url\(([^)]*)\)', css, re.I)]


class _Page(HTMLParser):
    _URLS = {'src', 'href', 'action', 'formaction', 'poster', 'data', 'srcset', 'background', 'xlink:href', 'ping', 'manifest'}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.tags, self.scripts, self.css, self.problems = {}, [], [], []
        self.handlers, self.title, self._open = [], '', None

    def handle_starttag(self, tag, attrs):
        args = {k: v or '' for k, v in attrs}
        self.tags.setdefault(tag, args)
        self._open = tag
        if tag in ('iframe', 'object', 'embed', 'base', 'link', 'frame', 'applet', 'portal'):
            self.problems.append(f'Remove <{tag}>: the page must be self-contained.')
        if tag == 'meta' and args.get('http-equiv', '').lower() == 'refresh':
            self.problems.append('Remove the meta refresh.')
        if tag == 'meta' and args.get('http-equiv', '').strip().lower() == 'content-security-policy':
            self.problems.append('Remove the Content-Security-Policy meta: Python adds its own.')
        if tag == 'script':
            self.scripts.append('')
            if args.get('type', 'text/javascript').lower() not in ('', 'text/javascript', 'application/json'):
                self.problems.append('Use classic inline scripts (no type="module").')
            if args.get('type', '').lower() == 'application/json':
                self._open = 'data'
        for key, value in args.items():
            if key.startswith('on'):
                self.handlers.append(value)
            elif key == 'style':
                self.css.append(value)
            elif key in self._URLS and not value.startswith('#') and not re.match(r'data:(?:image|audio|font)/', value):
                self.problems.append(f'{tag} {key} must be an internal #id or a data: asset; inline everything else.')

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        self._open = None

    def handle_endtag(self, tag):
        self._open = None

    def handle_data(self, data):
        if self._open == 'script':
            self.scripts[-1] += data
        elif self._open == 'style':
            self.css.append(data)
        elif self._open == 'title':
            self.title += data


def inline_scripts(text):
    page = _Page()
    page.feed(text)
    return [s for s in page.scripts if s.strip()]


def _html(text, siblings):
    page = _Page()
    page.feed(text)
    page.close()
    problems, code = page.problems, '\n'.join([*page.scripts, *page.handlers])
    if not text.lower().startswith('<!doctype html>') or not re.search(r'</html>\s*\Z', text, re.I):
        problems.append('Start with <!doctype html> and finish with </html>; the file must be complete.')
    if not page.tags.get('html', {}).get('lang') or not page.title.strip():
        problems.append('Set <html lang="..."> and a non-empty <title>.')
    if 'viewport' not in page.tags.get('meta', {}).get('name', '') and not re.search(r'name\s*=\s*["\']?viewport', text, re.I):
        problems.append('Add the viewport meta tag.')
    if _URL.search(text.replace(_SVG, '')) or re.search(r'[\'"(=`]\s*//[\w-]+\.', text):
        problems.append('Remove every external URL; no CDN, link, image or API outside the file.')
    if any(not m.startswith(('#', 'data:')) for m in _css_urls(' '.join(page.css))) or any('@import' in c for c in page.css):
        problems.append('CSS may only use data: assets; no url() or @import of other files.')
    problems += _js_policy(code)
    if not code.strip() or not (page.handlers or re.search(r'\baddEventListener\s*\(|\.on[a-z]+\s*=', code)):
        problems.append('Add inline JavaScript that reacts to user input (addEventListener).')
    return problems


def seal(text, service=False):
    """The page as delivered: the content security policy first. It stops requests, not navigation to another page. The page of
    a service may ask its own server and nobody else."""
    policy = CSP.replace("connect-src 'none'", "connect-src 'self'") if service else CSP
    start = re.match(r'\s*<!doctype html>', text, re.I)
    end = start.end() if start else 0
    return f'{text[:end]}<meta http-equiv="Content-Security-Policy" content="{policy}"><meta charset="utf-8">{text[end:]}'


def _js_policy(code):
    return [f'Remove {name} from the JavaScript.' for pattern, name in _JS_FORBIDDEN if re.search(pattern, code)]


def _js_code(text):
    """The code without comments and string contents; `${...}` expressions of templates stay."""
    def blank(found):
        token = found[0]
        if token.startswith('`'):
            return '` ' + ' '.join(re.findall(r'\$\{((?:[^{}]|\{[^{}]*\})*)\}', token)) + ' `'
        if token.startswith(('//', '/*')):
            return ' '
        return ' /./ ' if token.lstrip().startswith('/') else '""'
    return _JS_TOKEN.sub(blank, text)


def _js_runtime(text):
    """Reflection, and the runtime globals a pure file has no use for. A name the file declares itself is its own."""
    code = _js_code(text)
    problems = [f'Remove {name} from the JavaScript.' for pattern, name in _JS_REFLECTION if re.search(pattern, code)]
    parameters = {part.split('=')[0].strip(' .') for groups in _JS_PARAMETERS.findall(code)
                  for group in groups for part in group.split(',')}
    used = [name for name in ('process', 'require', 'globalThis')
            if name not in parameters and not re.search(rf'\b(?:const|let|var|function|class)\s+{name}\b', code)
            and re.search(rf'(?<![\w$])(?<!(?<!\.)\.){name}(?![\w$])(?!\s*:)', code)]
    if used:
        problems.append(f'Do not use process, require or globalThis (found {", ".join(used)}); write pure ES modules.')
    return problems


def _js_imports(text, siblings, extra=()):
    names, problems = [a or b for a, b in _JS_IMPORT.findall(text)], []
    own = [n[2:] for n in names if n.startswith('./')]
    for name in names:
        if name not in extra and not name.startswith('./'):
            problems.append(f'Import not allowed: {name}. Use only ./file.mjs' + (f' and {", ".join(extra)}.' if extra else '.'))
    if siblings is not None:
        problems += [f'Import ./{n} does not match a supplied file ({_names(siblings, ".mjs")}).' for n in own if n not in siblings]
    return own, problems


def _names(siblings, suffix):
    return ', '.join(sorted(n for n in siblings if n.endswith(suffix))) or 'none supplied'


def _js_module(text, siblings):
    _, problems = _js_imports(text, siblings)
    problems += [*_js_policy(text), *_js_runtime(text)]
    if not re.search(r'^\s*export\s+(?:default\b|async\b|function\b|class\b|const\b|let\b|\{)', text, re.M):
        problems.append('Export at least one function, class or constant.')
    return problems


def _js_tests(text, siblings):
    own, problems = _js_imports(text, siblings, ('node:test', 'node:assert', 'node:assert/strict'))
    problems += [*_js_policy(text), *_js_runtime(text)]
    if 'node:test' not in text or not re.search(r'\b(?:test|it)\s*\(', text):
        problems.append('Import test from "node:test" and define at least one test(...).')
    asserting = {'assert'} | {
        name for clause in re.findall(r'import\s+([^;\'"]+?)\s+from\s*[\'"]node:assert(?:/strict)?[\'"]', text)
        for name in re.findall(r'[A-Za-z_$][\w$]*', re.sub(r'(?:[\w$]+|\*)\s+as\s+', '', clause))}
    if not any(re.search(rf'(?<![\w$.]){re.escape(n)}\s*(?:\.\s*\w+\s*)?\(', text) for n in asserting):
        problems.append('Assert results with node:assert.')
    subjects = [n for n in own if not n.endswith('.test.mjs')]
    bound = re.findall(r'import\s+([^;]*?)\s+from\s*[\'"]\./[^\'"]+[\'"]', text)
    used = [n for clause in bound for n in re.findall(r'[A-Za-z_$][\w$]*', re.sub(r'(?:[\w$]+|\*)\s+as\s+', '', clause))]
    body = re.sub(_JS_IMPORT, '', text)
    if not subjects or not any(re.search(rf'(?<![\w$]){re.escape(n)}(?![\w$])', body) for n in used):
        problems.append('Import the module under test from ./<file>.mjs and call it in the tests.')
    return problems


def _outside(obj):
    """A module that is not on the allow list, reached through one that is."""
    return isinstance(obj, types.ModuleType) and obj.__name__.split('.')[0] not in _IMPORTS | {'unittest'}


def _stdlib_use(tree):
    """Module objects may only be used as `module.member`, may not lead to other modules and may not be changed."""
    names, problems = {}, []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split('.')[0]
                if root in _IMPORTS | {'unittest'}:
                    names[alias.asname or root] = importlib.import_module(alias.name if alias.asname else root)
        elif isinstance(node, ast.ImportFrom) and node.module == 'sqlite3':
            problems += [f'Import not allowed: {alias.name} from sqlite3; use the connection you receive.' for alias in node.names if alias.name not in _SQLITE_NAMES]
        elif isinstance(node, ast.ImportFrom) and node.module and node.module.split('.')[0] in _IMPORTS | {'unittest'}:
            module = importlib.import_module(node.module.split('.')[0])
            for part in node.module.split('.')[1:]:
                module = getattr(module, part, None)
            for alias in node.names:
                value = getattr(module, alias.name, None)
                public = not alias.name.startswith('_') and hasattr(module, alias.name)  # `from re import __builtins__` is the whole interpreter
                if not public or alias.name in _PY_ATTRS or _outside(value) or _outside(module):
                    problems.append(f'Import not allowed: {alias.name} from {node.module}.')
                names[alias.asname or alias.name] = value
    inner = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    for node in ast.walk(tree):
        if id(node) in inner or not isinstance(node, (ast.Name, ast.Attribute)):
            continue
        root, chain = node, []
        while isinstance(root, ast.Attribute):
            chain.append(root.attr)
            root = root.value
        if not isinstance(root, ast.Name) or root.id not in names:
            continue
        value, used = names[root.id], '.'.join([root.id, *reversed(chain)])
        if not chain and not isinstance(node.ctx, ast.Load):
            if isinstance(value, types.ModuleType):
                problems.append(f'Do not reuse the name of the imported module {root.id}.')
            continue
        for attr in reversed(chain):
            value = getattr(value, attr, None)
            if _outside(value):
                problems.append(f'Not allowed: {used} reaches a module outside the allowed imports.')
                break
        else:
            if isinstance(value, types.ModuleType):
                problems.append(f'Use {used}.<member> directly; a module cannot be passed around or stored.')
            elif chain and not isinstance(node.ctx, ast.Load):
                problems.append(f'Do not change the standard library: {used}.')
    return problems


def _python(text, siblings, *, tests=False, more=()):
    from .local_workflow import _FORBIDDEN_CALLS
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError, RecursionError, MemoryError) as error:
        return None, {}, [f'Python syntax error: {getattr(error, "msg", error)} (line {getattr(error, "lineno", "?")}).']
    allowed = _IMPORTS | ({'unittest'} if tests else set()) | set(more)
    problems, own = [], {}
    called = {n.func.id for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)}
    bound = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)}
    bound |= {n.arg for n in ast.walk(tree) if isinstance(n, ast.arg)}
    banned = {n for n in _FORBIDDEN_CALLS if n in called or n not in bound}  # a variable called `input` is harmless
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            if isinstance(node, ast.ImportFrom) and (node.level or any(a.name == '*' for a in node.names)):
                problems.append('Use absolute imports of named objects only.')
                continue
            for alias in node.names if isinstance(node, ast.Import) else [node]:
                module = alias.name if isinstance(node, ast.Import) else node.module
                if module.startswith('test_'):
                    problems.append(f'A file must not import a test file: {module}.')
                if module.split('.')[0] in allowed and not module.startswith('unittest.mock'):
                    continue
                if module in sys.stdlib_module_names or '.' in module or (siblings is not None and f'{module}.py' not in siblings):
                    problems.append(f'Import not allowed: {module}. Allowed: {", ".join(sorted(allowed))}'
                                    + (f' and the supplied files ({_names(siblings, ".py")}).' if siblings is not None else '.'))
                elif isinstance(node, ast.Import):
                    own.setdefault(module, []).append((alias.asname or alias.name, None))
                else:
                    own.setdefault(module, []).extend((a.asname or a.name, a.name) for a in node.names)
        elif isinstance(node, ast.Name) and (node.id in banned or node.id.startswith('__') and node.id != '__name__'):
            problems.append(f'Name not allowed: {node.id}.')
        elif isinstance(node, ast.Attribute) and node.attr.startswith('__') and node.attr not in ('__name__', '__init__'):
            problems.append(f'Dunder access not allowed: {node.attr}.')
        elif isinstance(node, ast.Attribute) and node.attr in _PY_ATTRS:
            problems.append(f'Attribute not allowed: {node.attr}.')
        elif isinstance(node, ast.MatchClass) and any(a in _PY_ATTRS or a.startswith('__') for a in node.kwd_attrs):
            problems.append('Class patterns may not read interpreter attributes.')
    return tree, own, problems + _stdlib_use(tree)


def _python_module(text, siblings):
    tree, _, problems = _python(text, siblings)
    if tree is not None and not any(isinstance(n, (ast.FunctionDef, ast.ClassDef)) and not n.name.startswith('_') for n in tree.body):
        problems.append('Define at least one public function or class at module level.')
    return problems


def _public(text):
    """Module-level names of a subject file, or None when it cannot be known statically."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return None
    names = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)):
            names.add(node.name)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            names |= {(a.asname or a.name).split('.')[0] for a in node.names}
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            names |= {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}
        elif not isinstance(node, ast.Expr):
            return None
    return names


def _python_service(text, siblings):
    """One file with the server side of a product: SCHEMA and handle(db, account, method, path, data)."""
    tree, _, problems = _python(text, siblings, more=('sqlite3',))
    if tree is None:
        return problems
    names = {t.id: n.value for n in tree.body if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}
    schema = names.get('SCHEMA')
    if not isinstance(schema, ast.Constant) or not isinstance(schema.value, str) or not re.search(r'create\s+table\s+if\s+not\s+exists', schema.value, re.I):
        problems.append('Define SCHEMA as one text with CREATE TABLE IF NOT EXISTS statements.')
    elif not re.search(r'\baccount\b', schema.value):
        problems.append('Every table of a customer needs an account column, so that two customers never see each other.')
    found = {n.name: [a.arg for a in n.args.args] for n in tree.body if isinstance(n, ast.FunctionDef)}
    if found.get('handle') != ['db', 'account', 'method', 'path', 'data']:
        problems.append('Define handle(db, account, method, path, data).')
    if 'seed' in found and found['seed'] != ['db', 'account']:
        problems.append('seed takes (db, account).')
    modules = {a.asname or a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names if a.name == 'sqlite3'}
    called = {id(n.func) for n in ast.walk(tree) if isinstance(n, ast.Call)}
    stored = [n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store)] + [n.arg for n in ast.walk(tree) if isinstance(n, ast.arg)]
    for node in ast.walk(tree):
        if isinstance(node, ast.MatchClass) and set(node.kwd_attrs) & (_SQLITE_FILES | {'execute', 'executemany', 'executescript'}):
            problems.append('Class patterns may not reach the database functions.')
        if isinstance(node, ast.Attribute) and node.attr in ('execute', 'executemany', 'executescript') and id(node) not in called:
            problems.append(f'Line {node.lineno}: call {node.attr} directly; do not give it another name.')
        if isinstance(node, ast.Attribute) and (node.attr in _SQLITE_FILES or getattr(node.value, 'id', None) in modules and node.attr not in _SQLITE_NAMES):
            problems.append(f'Use the connection you receive: {node.attr} is not allowed.')
        if isinstance(node, ast.Call) and getattr(node.func, 'attr', '') in ('execute', 'executemany', 'executescript') and node.args:
            sql = node.args[0]
            if isinstance(sql, ast.Name):  # a constant of the module, written once
                sql = names.get(sql.id) if stored.count(sql.id) == 1 else None
            if not isinstance(sql, ast.Constant) or not isinstance(sql.value, str):
                problems.append(f'Line {node.lineno}: never build SQL from pieces; write the whole statement and pass the values as parameters.')
            elif (re.search(r'\b(?:from|into|update)\s+(?!json_each\b)\w', sql.value, re.I)
                  and not re.search(r'\baccount\b', re.sub(r'--[^\n]*|/\*.*?\*/|\'[^\']*\'', ' ', sql.value, flags=re.S))):
                problems.append(f'Line {node.lineno}: this statement does not say of which account; filter by it or store it.')
    return list(dict.fromkeys(problems))


def _python_tests(text, siblings):
    tree, own, problems = _python(text, siblings, tests=True)
    if tree is None:
        return problems
    methods = [m for c in tree.body if isinstance(c, ast.ClassDef) for m in c.body
               if isinstance(m, ast.FunctionDef) and m.name.startswith('test')]
    if not methods:
        problems.append('Define a unittest.TestCase class with test_ methods.')
    defined = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
    builtin = {name for name in dir(unittest.TestCase) if name.startswith('assert')}
    for node in ast.walk(tree):
        for decorator in node.decorator_list if isinstance(node, defined) else ():
            target = decorator.func if isinstance(decorator, ast.Call) else decorator
            label = getattr(target, 'attr', getattr(target, 'id', ''))
            if label.startswith('skip') or label == 'expectedFailure':
                problems.append(f'Remove {label}: a skipped or expected-to-fail test proves nothing.')
        owners = {'self', 'cls', *(c.name for c in tree.body if isinstance(c, ast.ClassDef))}
        label = node.name if isinstance(node, defined[:2]) else (
            node.attr if isinstance(node, ast.Attribute) and not isinstance(node.ctx, ast.Load)
            and getattr(node.value, 'id', None) in owners else '')
        if label in builtin or label in _PY_OVERRIDES:
            problems.append(f'Do not define or replace {label}: the standard unittest behaviour decides the result.')
    called = lambda node, names: any(isinstance(n, ast.Attribute) and n.attr in names for n in ast.walk(node))
    helpers = {f.name for f in ast.walk(tree) if isinstance(f, ast.FunctionDef) and not f.name.startswith('test')
               and called(f, builtin)}  # a helper counts only when it really asserts
    if any(not called(m, builtin | helpers) for m in methods):
        problems.append('Every test method needs at least one self.assert... call.')
    subjects = {m: bound for m, bound in own.items() if not m.startswith('test_')}
    used = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
    if not any(name in used for bound in subjects.values() for name, _ in bound):
        problems.append('Import the module under test and call it in the tests.')
    for module, bound in subjects.items():
        names = _public((siblings or {}).get(f'{module}.py', '')) if siblings else None
        if names is None:
            continue
        wanted = {original for _, original in bound if original}
        aliases = {name for name, original in bound if original is None}
        wanted |= {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in aliases}
        problems += [f'{module}.py does not define {name}.' for name in sorted(wanted - names)]
    return problems


def _source(text, siblings):
    """Source of a language whose program is not connected to the factory: only its completeness can be read."""
    code = re.sub(r'""".*?"""|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n]){1,8}\'|//[^\n]*|/\*.*?\*/', ' ', text, flags=re.S)
    problems, stack = [], []
    for char in code:
        if char in '([{':
            stack.append(char)
        elif char in ')]}' and (not stack or stack.pop() != {')': '(', ']': '[', '}': '{'}[char]):
            stack = ['unbalanced']
            break
    if stack or '/*' in code:
        problems.append('Brackets or comments are not balanced; the file must be complete.')
    if '{' not in code:
        problems.append('Write the real code of the file, not a description of it.')
    if _PLACEHOLDER.search(text) or re.search(r'NotImplementedException|//\s*(?:\.\.\.|implement (?:here|this)|your code)', text, re.I):
        problems.append('Finish every function: no TODO, no NotImplementedException and no "implement here".')
    return problems


def _openscad(text, siblings):
    code = re.sub(r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*.*?\*/', ' ', text, flags=re.S)
    problems, stack = [], []
    for char in code:
        if char in '([{':
            stack.append(char)
        elif char in ')]}' and (not stack or stack.pop() != {')': '(', ']': '[', '}': '{'}[char]):
            stack = ['unbalanced']
            break
    if stack or '"' in code or '/*' in code:
        problems.append('Brackets, strings or comments are not balanced; the file must be complete.')
    if re.search(r'\b(?:include|use)\s*<|\b(?:import|surface)\s*\(', code):
        problems.append('Do not include, use or import other files.')
    if not re.search(r'\b(?:cube|sphere|cylinder|polyhedron|linear_extrude|rotate_extrude)\s*\(', code):
        problems.append('Create at least one solid (cube, sphere, cylinder, polyhedron or an extrusion).')
    return problems


# What a generated game has no use for: the system, other programs and the network.
_GD_FORBIDDEN = (
    # Only these members of OS; the bare name could be stored and used under another one.
    (r'\bOS\b(?!\s*\.\s*(?:get_name|has_feature|is_debug_build|get_locale\w*|low_processor_usage_mode|is_stdout_verbose)\b)|'
     r'\b(?:get_cmdline\w*|read_\w*from_stdin|get_environment|shell_open)\b', 'operating system calls'),
    (r'\bFileAccess\b(?!\s*\.\s*(?:open|file_exists|READ|WRITE|READ_WRITE|WRITE_READ)\b|\s*(?:=|:=|\)|,|:|->|\n|$))|=\s*FileAccess\s*(?:\n|;|$)',
     'other uses of FileAccess than open and file_exists'),
    (r'\b(?:HTTPRequest|HTTPClient|StreamPeer\w+|PacketPeer\w+|TCPServer|UDPServer|WebSocket\w+|WebRTC\w+|ENet\w+|UPNP|'
     r'MultiplayerAPI|JavaScriptBridge)\b', 'network access'),
    (r'\b(?:GDExtension\w*|EditorPlugin|EditorScript|Expression|ClassDB)\b|\b(?:GDScript|Thread|Mutex)\s*\.\s*new\b|\bsource_code\b',
     'extensions, editor code or code made at run time'),
    (r'\b(?:DirAccess|ResourceSaver)\b', 'folder access'))


def _godot_code(text):
    # One pass from left to right, so a # inside any kind of string is not a comment and a quote in a comment is not a string.
    code = re.sub(r'(""".*?"""|\'\'\'.*?\'\'\'|"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\')|#[^\n]*',
                  lambda found: '""' if found[1] else ' ', text, flags=re.S)
    problems = [f'Remove {name}.' for pattern, name in _GD_FORBIDDEN if re.search(pattern, code)]
    if '_factory_' in text:
        problems.append('Remove names reserved by the factory.')
    if any(not p.startswith(('user://', 'res://')) for p in re.findall(r'\bFileAccess\s*\.\s*open\w*\s*\(\s*"([^"]*)"', text)):
        problems.append('Open files only in user:// or res://.')
    if re.search(r'\bFileAccess\s*\.\s*open\w*\s*\(\s*[^"\s]', text):
        problems.append('Write the path of FileAccess.open as a literal text.')
    if re.search(r'["\']/(?:proc|out|work|opt|usr|etc|dev|sys|tmp|home|mnt)\b', text):
        problems.append('Remove absolute paths; use res:// or user://.')
    if re.search(r'"(?:https?|file|uid)://', text):
        problems.append('Remove external addresses and uid:// references; use res://<file>.')
    if any('/' in name for name in re.findall(r'"res://([^"]*)"', text)):
        problems.append('All files are in res:// without folders.')
    return problems


def _godot_script(text, siblings):
    problems = _godot_code(text)
    if not re.search(r'^\s*(?:class_name\s+\w+\s+)?extends\s+[A-Za-z"]', text, re.M):
        problems.append('Start the script with extends <node type>.')
    if not re.search(r'^(?:static )?func \w+\s*\(', text, re.M):
        problems.append('Define at least one function; the file must be complete.')
    return problems


def _godot_scene(text, siblings):
    problems = _godot_code(text)
    if not re.match(r'\[gd_scene\b[^\]\n]*\bformat=3', text):
        problems.append('Start with [gd_scene format=3].')
    if not re.search(r'^\[node name="[^"]+" type="\w+"', text, re.M):
        problems.append('Add the root node: [node name="..." type="..."].')
    if 'script/source' in text:
        problems.append('Write scripts in their own .gd files, not inside the scene.')
    known = set(re.findall(r'^\[(?:ext|sub)_resource\b[^\]\n]*\bid="([^"]+)"', text, re.M))
    used = set(re.findall(r'\b(?:Ext|Sub)Resource\("([^"]+)"\)', text))
    if used - known:
        problems.append(f'Declare the resources used in the scene: {", ".join(sorted(used - known)[:6])}.')
    return problems


def _godot_project(text, siblings):
    problems = [p for p in _godot_code(text) if 'operating system' not in p]
    if not re.search(r'^config_version=5\s*$', text, re.M):
        problems.append('Set config_version=5.')
    if not re.search(r'^run/main_scene="res://[a-z0-9][a-z0-9_-]*\.tscn"\s*$', text, re.M):
        problems.append('Set run/main_scene="res://<scene>.tscn".')
    if re.search(r'^\[(?:editor_plugins|gdextension)\]', text, re.M):
        problems.append('Remove plugins and extensions.')
    return problems


def _godot_shader(text, siblings):
    ok = re.search(r'^\s*shader_type\s+(?:canvas_item|spatial|particles|sky|fog)\s*;', re.sub(r'/\*.*?\*/|//[^\n]*', '', text, flags=re.S))
    return [] if ok and re.search(r'\bvoid\s+(?:vertex|fragment|light|start|process|sky|fog)\s*\(', text) else [
        'Start with shader_type <kind>; and define vertex or fragment.']


_DXF_CODES = {'LINE': {10, 20, 11, 21}, 'CIRCLE': {10, 20, 40}, 'ARC': {10, 20, 40, 50, 51}, 'LWPOLYLINE': {10, 20},
              'TEXT': {1, 10, 20}}


def _dxf(text, siblings):
    lines = text.splitlines()
    if len(lines) % 2:
        return ['Write group codes and values as pairs of lines; the line count must be even.']
    pairs, problems = [], []
    for n in range(0, len(lines), 2):
        code, value = lines[n].strip(), lines[n + 1].strip()
        if not re.fullmatch(r'\d{1,4}', code):
            return [f'Line {n + 1} must be a numeric group code.']
        if 10 <= int(code) <= 59 and not (_NUMBER.match(value) and math.isfinite(float(value))):
            return [f'Line {n + 2} must be a finite number for group code {code}.']
        pairs.append((int(code), value))
    if not pairs or pairs[-1] != (0, 'EOF') or (0, 'EOF') in pairs[:-1]:
        problems.append('Finish with exactly one 0/EOF pair.')
    sections, name, entities = {}, None, []
    for index, (code, value) in enumerate(pairs):
        if (code, value) == (0, 'SECTION'):
            if name is not None or index + 1 >= len(pairs) or pairs[index + 1][0] != 2:
                return [*problems, 'Each SECTION needs a name (group code 2) and must be closed before the next one.']
            name = pairs[index + 1][1]
            if name in sections:
                return [*problems, f'Section {name} appears twice.']
            sections[name] = []
        elif (code, value) == (0, 'ENDSEC'):
            if name is None:
                return [*problems, 'ENDSEC without an open SECTION.']
            name = None
        elif name is not None and code == 0:
            sections[name].append(value)
            if name == 'ENTITIES':
                entities.append((value, set()))
        elif name == 'ENTITIES' and entities:
            entities[-1][1].add(code)
    if name is not None:
        problems.append(f'Close section {name} with 0/ENDSEC.')
    if 'HEADER' not in sections or not sections.get('ENTITIES'):
        problems.append('Include a HEADER section and an ENTITIES section with at least one entity.')
    drawn = False
    for kind, codes in entities:
        if kind in _DXF_CODES:
            missing = sorted(_DXF_CODES[kind] - codes)
            drawn = drawn or not missing
            if missing:
                problems.append(f'A {kind} entity lacks group codes {", ".join(map(str, missing))}.')
    if entities and not drawn:
        problems.append(f'Draw at least one {", ".join(_DXF_CODES)} entity with its coordinates.')
    return problems


def _stl(text, siblings):
    lines = [line.split() for line in text.splitlines() if line.strip()]
    if len(lines) < 2 or lines[0][0] != 'solid' or lines[-1][0] != 'endsolid':
        return ['Start with "solid <name>" and finish with "endsolid <name>"; the file must be complete.']
    body, shape = lines[1:-1], ('facet', 'outer', 'vertex', 'vertex', 'vertex', 'endloop', 'endfacet')
    if len(body) % 7 or len(body) < 28:
        return ['Write at least four complete facets of seven lines: facet normal, outer loop, three vertex lines, endloop, endfacet.']
    seen = set()
    for n in range(0, len(body), 7):
        facet, number = body[n:n + 7], n // 7 + 1
        values = [facet[0][2:], *(row[1:] for row in facet[2:5])]
        if (tuple(row[0] for row in facet) != shape or facet[0][1:2] != ['normal'] or facet[1] != ['outer', 'loop']
                or len(facet[5]) != 1 or len(facet[6]) != 1):
            return [f'Facet {number} does not follow the ASCII STL syntax.']
        if any(len(v) != 3 or not all(_NUMBER.match(x) and math.isfinite(float(x)) for x in v) for v in values):
            return [f'Facet {number} needs three finite numbers in its normal and in every vertex.']
        if len({tuple(map(float, v)) for v in values[1:]}) != 3:
            return [f'Facet {number} is degenerate: its vertices must differ.']
        corners = frozenset(tuple(map(float, v)) for v in values[1:])
        if corners in seen:
            return [f'Facet {number} repeats another facet.']
        seen.add(corners)
    return []


# --- the single registry of types ---------------------------------------------------------------------------
# extensions, max_bytes, rules (sent to the worker), runner (None = static only), level (highest reachable).
# Optional: name (file-name pattern), subject (type a test must depend on), tool + limitation (what is not proven here).
# Small limits on purpose: a file another deliverable depends on must fit the local 8192-byte context with it.

TYPES = {
    'doc/markdown': {
        'extensions': ('.md',), 'max_bytes': 16_000, 'rich_bytes': 16_000, 'runner': None, 'level': 'static-valid', 'check': _markdown,
        'limitation': 'the content is not verified, only the structure',
        'rules': 'Write a complete markdown document with headings, concrete content and no placeholders. No URLs or HTML; '
                 'code goes in its own ``` fences. Label anything not supported by the supplied material as an assumption.'},
    'data/json': {
        'extensions': ('.json',), 'max_bytes': 2_400, 'rich_bytes': 16_000, 'runner': None, 'level': 'static-valid', 'check': _json,
        'limitation': 'the values are not verified, only the structure',
        'rules': 'Write strict JSON: one non-empty object or array, unique keys, no comments, NaN or trailing commas. '
                 'Fictional sample data only.'},
    'data/csv': {
        'extensions': ('.csv',), 'max_bytes': 2_400, 'rich_bytes': 16_000, 'runner': None, 'level': 'static-valid', 'check': _csv,
        'limitation': 'the values and totals are not verified, only the structure',
        'rules': 'Write comma-separated CSV with one header row of unique names and the same column count in every row. '
                 'Cells never start with =, @, + or - except numbers. Fictional data only.'},
    'image/svg': {
        'extensions': ('.svg',), 'max_bytes': 8_000, 'rich_bytes': 24_000, 'runner': None, 'level': 'static-valid', 'check': _svg,
        'limitation': 'nothing is measured in it; the evaluator looks at its picture',
        'rules': f'Write one standalone SVG: root <svg xmlns="{_SVG}" viewBox="...">, well-formed XML, visible shapes. '
                 'No script, event attributes, foreignObject, DOCTYPE, external images, fonts or links.'},
    'web/html-app': {
        'extensions': ('.html',), 'max_bytes': 24_000, 'rich_bytes': 40_000, 'runner': 'node', 'level': 'functionally-verified', 'check': _html,
        'tool': 'browser', 'played': True,
        'rules': 'Write one self-contained interactive HTML5 page: doctype, html lang, title, viewport, inline CSS and classic '
                 'inline JavaScript with addEventListener. It is opened and used in Chromium on a desktop and a phone screen, so it must '
                 'look finished on both and give every control a name. It must work from a local file: no external URL, CDN, import, '
                 'network call, eval or document.write. Use textContent for user text. Never ask for payment or personal '
                 'data; orders are simulated.'},
    'service/python-app': {
        'extensions': ('.py',), 'max_bytes': 6_000, 'rich_bytes': 20_000, 'runner': None, 'level': 'functionally-verified', 'check': _python_service,
        'name': r'(?!test_)[a-z][a-z0-9_]{0,40}\.py', 'tool': 'python', 'played': True,
        'rules': 'Write the server side in one Python 3 file. SCHEMA: one text of CREATE TABLE IF NOT EXISTS for SQLite; every customer table has an '
                 'account column. handle(db, account, method, path, data) returns (status, dict). db: open sqlite3 connection, rows by name, saved only '
                 'when status < 300. Filter every query by account, except what the criteria say that everybody shares. path starts with /api/; data joins JSON body and query values. A creation answers '
                 '201 with the new "id"; refuse with 400, 404 or 409 and {"error": "<what to correct>"}. Optional seed(db, account): a few fictional '
                 'records. Whole parameterised SQL. No files, network or threads. Imports: sqlite3, re, json, datetime, math, decimal.'},
    'code/python-module': {
        'extensions': ('.py',), 'max_bytes': 2_600, 'rich_bytes': 16_000, 'runner': 'python', 'level': 'functionally-verified',
        'check': _python_module, 'name': r'(?!test_)[a-z][a-z0-9_]{0,40}\.py',
        'limitation': 'functionally verified only through a code/python-tests deliverable',
        'rules': 'Write a pure Python 3 module with public functions or classes and docstrings. No I/O, network, printing, '
                 f'eval or dunder access. Allowed imports: {", ".join(sorted(_IMPORTS))}.'},
    'code/python-tests': {
        'extensions': ('.py',), 'max_bytes': 3_200, 'rich_bytes': 12_000, 'runner': 'python', 'level': 'functionally-verified',
        'check': _python_tests, 'name': r'test_[a-z0-9_]{1,40}\.py', 'subject': 'code/python-module',
        'rules': 'Write a unittest module that imports the supplied Python module by its file name and calls it. One TestCase '
                 'class, test_ methods with self.assert... calls, normal and edge cases. No I/O, network or other imports '
                 'than unittest and pure standard-library helpers.'},
    'code/js-module': {
        'extensions': ('.mjs',), 'max_bytes': 2_600, 'rich_bytes': 16_000, 'runner': 'node', 'level': 'functionally-verified',
        'check': _js_module, 'name': r'[a-z][a-z0-9_-]{0,40}\.mjs', 'tool': 'node',
        'limitation': 'functionally verified only through a code/js-tests deliverable',
        'rules': 'Write a pure ES module with named exports. No DOM, network, eval, dynamic import, process, require or '
                 'globalThis; import nothing except supplied ./files.'},
    'code/js-tests': {
        'extensions': ('.test.mjs',), 'max_bytes': 3_200, 'rich_bytes': 12_000, 'runner': 'node', 'level': 'functionally-verified',
        'check': _js_tests, 'name': r'[a-z][a-z0-9_-]{0,40}\.test\.mjs', 'subject': 'code/js-module', 'tool': 'node',
        'rules': 'Write tests with import test from "node:test" and import assert from "node:assert/strict". Import the '
                 'supplied module from ./<file>.mjs, call it and assert results, with normal and edge cases. Nothing else is '
                 'importable.'},
    'code/source': {
        'extensions': ('.cs', '.cpp', '.hpp', '.java', '.kt', '.swift', '.go', '.rs', '.ts'), 'max_bytes': 6_000, 'rich_bytes': 20_000, 'runner': None,
        'level': 'static-valid', 'check': _source, 'name': r'[A-Za-z][A-Za-z0-9_]{0,47}\.(?:cs|cpp|hpp|java|kt|swift|go|rs|ts)', 'tool': 'compiler',
        'limitation': 'it was neither compiled nor run: the program of this language is not connected to the factory',
        'rules': 'Write one complete source file of the language of its extension, as a senior of that platform would deliver it: real code, explicit '
                 'types, errors handled and no pending parts. Say in a comment at the top which version of the platform it needs.'},
    'cad/openscad': {
        'extensions': ('.scad',), 'max_bytes': 8_000, 'rich_bytes': 24_000, 'runner': None, 'level': 'functionally-verified', 'check': _openscad,
        'tool': 'openscad', 'played': True,
        'rules': 'Write a parametric OpenSCAD file: named dimensions in millimetres first, then modules and at least one solid. '
                 'Balanced brackets, no include, use, import or surface.'},
    'godot/project': {
        'extensions': ('project.godot',), 'max_bytes': 2_600, 'rich_bytes': 12_000, 'runner': None, 'level': 'functionally-verified',
        'check': _godot_project, 'name': r'project\.godot', 'tool': 'godot', 'played': True,
        'rules': 'Write the project.godot of a Godot 4.8 project: config_version=5, [application] with config/name and '
                 'run/main_scene="res://<scene>.tscn", [display], [input] with every action (keyboard and gamepad events in the '
                 'Object(InputEventKey, ...) text form) and [rendering] renderer/rendering_method="gl_compatibility". All files '
                 'are in res:// without folders. No plugins.'},
    'godot/scene': {
        'extensions': ('.tscn',), 'max_bytes': 6_000, 'rich_bytes': 20_000, 'runner': None, 'level': 'functionally-verified',
        'check': _godot_scene, 'tool': 'godot', 'part_of': 'godot/project',
        'rules': 'Write one Godot 4.8 text scene: [gd_scene format=3], ext_resource lines with path="res://<file>" and an id, '
                 'sub_resource blocks before the nodes, then the node tree with groups. Reference only files of this project; '
                 'every node that a script reads must exist. No embedded scripts.'},
    'godot/script': {
        'extensions': ('.gd',), 'max_bytes': 6_000, 'rich_bytes': 20_000, 'runner': None, 'level': 'functionally-verified',
        'check': _godot_script, 'tool': 'godot', 'part_of': 'godot/project',
        'rules': 'Write one complete GDScript 2 file for Godot 4.8: extends, typed variables, @export for tuning values, tabs for '
                 'indentation, _physics_process for movement and input through named actions. Draw with nodes, _draw, shaders, '
                 'particles or the supplied textures. No network, no operating system calls, no files outside res:// and user://.'},
    'godot/shader': {
        'extensions': ('.gdshader',), 'max_bytes': 4_000, 'rich_bytes': 8_000, 'runner': None, 'level': 'functionally-verified',
        'check': _godot_shader, 'tool': 'godot', 'part_of': 'godot/project',
        'rules': 'Write one Godot 4.8 shader: shader_type first, uniforms with hints and defaults, then vertex and fragment as '
                 'needed. It must compile in the Compatibility renderer.'},
    'cad/dxf': {
        'extensions': ('.dxf',), 'max_bytes': 16_000, 'rich_bytes': 16_000, 'runner': None, 'level': 'static-valid', 'check': _dxf,
        'tool': 'CAD viewer', 'limitation': 'no CAD program opens the drawing here',
        'rules': 'Write an ASCII DXF: every group code and value on its own line, a HEADER section, an ENTITIES section with '
                 'LINE, CIRCLE, ARC, LWPOLYLINE or TEXT entities, each closed with 0/ENDSEC, and a final 0/EOF.'},
    'model/stl-ascii': {
        'extensions': ('.stl',), 'max_bytes': 24_000, 'runner': None, 'level': 'static-valid', 'check': _stl,
        'tool': 'slicer', 'limitation': 'printability and a watertight surface are not checked',
        'rules': 'Write an ASCII STL: solid <name>, facets of seven lines (facet normal, outer loop, three vertex lines, '
                 'endloop, endfacet), endsolid <name>. Finite coordinates in millimetres, outward normals, closed surface.'},
}


def limit(type, worker=None):
    """Bytes a file of this type may have. The small local worker keeps the sizes that fit its 8192-token context; a larger
    worker may write what a professional file of that kind needs."""
    spec, room = TYPES[type], getattr(worker, 'file_limit', 6_000)
    return min(room, spec.get('rich_bytes', spec['max_bytes']) if room > 6_000 else spec['max_bytes'])


def role(contract):
    """Which role of the profile writes one file: `coder` for programs, `worker` for documents, data and drawings."""
    kind = contract.get('type')
    if kind is None:  # the files of the older template say only their name
        return 'worker' if str(contract.get('path', '')).endswith(('.md', '.json', '.csv')) else 'coder'
    return 'coder' if kind.startswith(('code/', 'web/', 'service/', 'godot/', 'cad/openscad')) else 'worker'


def ceiling(type, worker=None):
    """Bytes that are still accepted. A larger worker is asked for `limit` and has room over it: a good file that comes out
    somewhat longer is kept instead of thrown away with the work that depends on it."""
    asked, room = limit(type, worker), getattr(worker, 'file_limit', 6_000)
    return min(room, asked * 8 // 5) if room > 6_000 else asked


def check(type, text, *, siblings=None):
    """Problems of one file, empty when statically valid. `siblings` maps file names to the texts it may use;
    without them (None or empty) an unknown import is left for the check that sees every file."""
    siblings = siblings or None
    spec = TYPES.get(type) if isinstance(type, str) else None
    if spec is None:
        return [f'Unknown deliverable type {type!r}. Known types: {", ".join(TYPES)}.']
    if not isinstance(text, str) or not text.strip():
        return ['The file is empty.']
    try:
        size = len(text.encode())
    except UnicodeError:
        return ['The file is not valid UTF-8 text.']
    most = min(LargeWorker.file_limit, spec['rich_bytes'] * 8 // 5) if 'rich_bytes' in spec else spec['max_bytes']
    if size > most:
        return [f'The file has {size} bytes; the limit is {most}.']
    if re.search(r'[\x00-\x08\x0b\x0c\x0e-\x1f]', text) or contains_secret(text):
        return ['The file contains control characters or something that looks like a credential.']
    return list(dict.fromkeys(spec['check'](text.strip() if type != 'cad/dxf' else text.rstrip('\n'), siblings)))


def check_path(type, path):
    """A deliverable is one flat file whose name fits its type and cannot shadow a runtime module."""
    spec = TYPES.get(type) if isinstance(type, str) else None
    if spec is None:
        return [f'unknown type {type!r}']
    pattern = spec.get('name') or r'[a-z0-9][a-z0-9_-]{0,47}(?:' + '|'.join(map(re.escape, spec['extensions'])) + ')'
    try:
        fits = isinstance(path, str) and re.fullmatch(pattern, path) and len(path_parts(path)) == 1
    except AuthorizationError:
        fits = False
    if not fits:
        return [f'path must be one lower-case file name ending in {" or ".join(spec["extensions"])}'
                + (f' that matches {spec["name"]}' if 'name' in spec else '') + ', without folders or credential-like names']
    if path == 'serve.py' or re.fullmatch(r'checks(-\d+)?\.json', path):
        return [f'{path} is the name of a file that is delivered with every service; choose another name']
    if path.endswith('.py') and path[:-3] in sys.stdlib_module_names:
        return [f'{path} would shadow a Python standard module; choose another name']
    return []


def available(type):
    """(True, limitation or None) when this machine can reach the type's level; limitation says what stays unproven."""
    spec = TYPES.get(type) if isinstance(type, str) else None
    if spec is None:
        return False, f'no contract for {type}: the tool that writes and checks it is not integrated'
    limitation = spec.get('limitation')
    from . import toolchains
    adapter = toolchains.for_type(type)
    if adapter is not None and adapter.check is not None:
        lacking = next((part for part in (*adapter.needs, adapter.id) if toolchains.status(part)['state'] != toolchains.READY), None)
        if lacking:
            state = toolchains.status(lacking)['state']
            return False, (f'{toolchains.get(lacking).name} is {state} here, so files of this type are only checked statically'
                           + ('; ./factory hr tool install ' + adapter.id if state == toolchains.INSTALLABLE else ''))
        return True, limitation
    if spec['runner'] == 'node':
        from .broker.sandbox_run import find_node
        if find_node() is None:
            missing = 'Node 22.8 or later was not found, so JavaScript is only checked statically'
            return spec['level'] == 'static-valid', '; '.join(filter(None, (missing, limitation)))
    return True, limitation


def catalog():
    """One line per type for the Director guide."""
    lines = []
    for name, s in TYPES.items():
        size = f'up to {s["max_bytes"]} bytes local' + (f', {s["rich_bytes"]} Claude' if 'rich_bytes' in s else '')
        proof = (f'; {s["limitation"]}' if s.get('limitation') else '; verified when its `play` passes in the real tool' if s.get('played')
                 else f'; verified with its {s["part_of"]}' if 'part_of' in s else '')
        lines.append(f'- `{name}` ({"/".join(s["extensions"])}, {size}) — {s["level"]}{proof}')
    return '\n'.join(lines)
