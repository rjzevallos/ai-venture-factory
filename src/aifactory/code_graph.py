"""Optional Graphify over an operator-admitted code snapshot, not over the project tree."""

import json
import os
from pathlib import Path
import re
from tempfile import TemporaryDirectory

from .adapters.transport import capture_local
from .authorization import contains_secret
from .broker.isolation import runtime_mounts
from .checkpoints import _locked_directory, _replace_private_record
from .reporting.validator import read_regular

_VERSION = '0.9.133'
_CODE = {'.py', '.js', '.jsx', '.ts', '.tsx', '.go', '.rs', '.java', '.c', '.h', '.cpp', '.cs', '.rb', '.swift'}
_PRIVATE = re.compile(r'(^|[-_.])(private|credential[s]?|secret[s]?|session[s]?|token[s]?)([-_.]|$)', re.I)
_GRAPH_LIMIT = 4_000_000
_RECORD = 'snapshot.json'
_ENTRY = (
    'import importlib.metadata as m, runpy, sys; sys.path.insert(0,"/engine"); '
    f'assert m.version("graphifyy")=={_VERSION!r}, "wrong Graphify version"; '
    'sys.argv[0]="graphify"; runpy.run_module("graphify",run_name="__main__")'
)


def _source(workspace, name):
    try:
        path = workspace.path(name)
        if path.is_file() and path.suffix in _CODE and not any(part.startswith('.') or _PRIVATE.search(part) for part in Path(name).parts):
            return path
    except ValueError:
        pass
    raise ValueError(f'{name}: not admitted. It has to be a source file inside the project, with letters, digits, "-", "_" or "." in its path and '
                     'without words such as token, secret or session')


def _stamp(path):
    info = path.stat(follow_symlinks=False)
    return [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns]


def _run(engine, scratch, *args, cap=32_768):
    if not engine:
        raise ValueError(f'Graphify {_VERSION} is optional; provide its isolated package tree via --engine')
    # Without a fixed seed the engine starts itself again and loses /engine. -I would ignore the seed; the environment is already
    # empty, and -P keeps the admitted sources out of the import path.
    result = capture_local((*runtime_mounts(), '--setenv', 'PYTHONHASHSEED', '0', '--ro-bind', str(engine), '/engine',
                            '--bind', str(scratch), '/work', '--chdir', '/work', '--',
                            '/usr/bin/python3', '-P', '-s', '-S', '-B', '-c', _ENTRY, *args),
                           scratch, timeout=60, output_limit=cap)
    # A query that is ambiguous (3) or matches nothing (4) is an answer, and the engine says it in its output.
    if result.failure or result.exit_code not in ((0, 3, 4) if args[0] == 'query' else (0,)):
        raise ValueError(f'Graphify did not complete locally ({result.failure or result.exit_code}). Its package tree has to be made for '
                         '/usr/bin/python3, 3.11.5 or later, with the command of the graphify skill')
    if contains_secret(result.stdout):
        raise ValueError('Graphify output contains a possible credential')
    return result.stdout


def _load(state):
    return json.loads(read_regular(state / _RECORD, _GRAPH_LIMIT + 100_000))


def _current(workspace, manifest):
    try:
        return all(_stamp(_source(workspace, name)) == old for name, old in manifest.items())
    except (ValueError, OSError):
        return False


def has_snapshot(project):
    try:
        return project.path('memory', 'code-graph', _RECORD).is_file()
    except (ValueError, OSError):
        return False


_USES = ('calls', 'indirect_call', 'uses', 'inherits', 'references')


def _name(row):
    return row['label'].removesuffix('()').lstrip('.')


def _relations(row, nodes, edges):
    """Who uses one node and what it uses, by file: what a question about dependencies needs, without opening the files."""
    found = {'used_by': {}, 'uses': {}, 'contains': []}
    for edge in edges:
        kind, source, target = edge.get('relation'), nodes.get(edge.get('source')), nodes.get(edge.get('target'))
        if source is None or target is None or source is target or row is not source and row is not target:
            continue
        if kind in _USES:
            key, other = ('uses', target) if row is source else ('used_by', source)
            where = str(edge.get('source_location', ''))[:12] if key == 'used_by' else str(other.get('source_location', ''))[:12]
            names = found[key].setdefault(other['source_file'], [])
            if (text := f'{_name(other)[:80]} {where}'.strip()) not in names:
                names.append(text)
        elif kind in ('contains', 'method') and row is source:
            found['contains'].append(_name(target)[:80])
    for edge in edges:  # a file that only imports it
        source = nodes.get(edge.get('source'))
        if edge.get('relation') == 'imports' and nodes.get(edge.get('target')) is row and source and source['source_file'] not in found['used_by']:
            found['used_by'][source['source_file']] = ['only imports it']
    return {key: value for key, value in found.items() if value}


def lookup(project, args):
    """Bounded structural lookup in the stored graph; no optional executable runs. The budget is in tokens, about four characters each."""
    if not isinstance(args, dict) or set(args) - {'term', 'budget'}:
        raise ValueError('only a term and a budget are accepted')
    term, budget = args.get('term'), args.get('budget', 800)
    if not isinstance(term, str) or not 1 <= len(term) <= 120 or type(budget) is not int or not 128 <= budget <= 2000:
        raise ValueError('invalid query or context budget')
    state = project.path('memory', 'code-graph')
    with _locked_directory(state, exclusive=False):
        snap = _load(state)
        if not _current(project.workspace(), snap['sources']):
            return {'graph': 'stale', 'nodes': []}
        graph = json.loads(snap['graph'])
    nodes = {row['id']: row for row in graph.get('nodes', []) if isinstance(row, dict) and row.get('file_type', 'code') == 'code'
             and all(isinstance(row.get(k), str) for k in ('id', 'label', 'source_file')) and row['source_file'] in snap['sources']}
    edges = [edge for edge in graph.get('links', graph.get('edges', [])) if isinstance(edge, dict)
             and all(isinstance(edge.get(k), str) for k in ('source', 'target'))]
    wanted = term.strip().removesuffix('()').casefold()
    exact = [row for row in nodes.values() if wanted == _name(row).casefold()
             or wanted == row['source_file'].casefold() and row['label'] == Path(row['source_file']).name]
    found = exact or [row for row in nodes.values() if wanted in _name(row).casefold()]
    related = len(found) == 1 or bool(exact)
    out = {'graph': 'current', 'nodes': [], 'truncated': False}
    if not found:
        return {**out, 'note': 'nothing in the indexed files defines this name; use the name of one file, class or function, or index its file'}

    def fits(value):
        return len(json.dumps(value, ensure_ascii=False)) <= 4 * budget
    for row in found:
        item = {'label': row['label'][:140], 'file': row['source_file'], 'location': str(row.get('source_location', ''))[:40]}
        if not fits({**out, 'nodes': [*out['nodes'], item]}):
            out['truncated'] = True
            break
        out['nodes'].append(item)
        for key, value in (_relations(row, nodes, edges) if related else {}).items():
            for part in value.items() if isinstance(value, dict) else [(None, value)]:
                held = item.get(key)
                item[key] = {**(held or {}), part[0]: part[1]} if part[0] else part[1]
                if not fits(out):  # say it and leave this file out, never half of a list as if it were whole
                    item.pop(key) if held is None else item.update({key: held})
                    out['truncated'] = True
    return out


def run(project, opts):
    workspace = project.workspace()
    state = project.path('memory', 'code-graph')
    if opts.action == 'status':
        if not has_snapshot(project):
            return {'engine_version': _VERSION, 'graph': 'missing'}
        with _locked_directory(state, exclusive=False):
            snapshot = _load(state)
        return {'engine_version': _VERSION, 'graph': 'current' if _current(workspace, snapshot['sources']) else 'stale'}
    engine = Path(opts.engine).resolve(strict=True) if opts.engine else None
    if engine:
        if (not engine.is_dir() or engine.stat().st_uid != os.getuid() or engine.stat().st_mode & 0o077
                or engine.is_relative_to(project.root.parent.parent) or project.root.parent.parent.is_relative_to(engine)
                or not (engine / f'graphifyy-{_VERSION}.dist-info' / 'METADATA').is_file()):
            raise ValueError('Graphify needs a private pinned package tree outside Factory projects')
        for item in engine.rglob('*'):
            if item.is_symlink() or not (item.is_file() or item.is_dir()):
                raise ValueError('Graphify package tree must contain only regular files and directories')
    if opts.action == 'refresh':
        if not 1 <= len(opts.file) <= 128 or len(set(opts.file)) != len(opts.file) or opts.term:
            raise ValueError('refresh requires 1–128 distinct --file paths and no query term')
        with _locked_directory(state, exclusive=True, create=True) as fd, TemporaryDirectory() as d:
            scratch = Path(d)
            sources = {}
            for name in opts.file:
                path = _source(workspace, name)
                sources[name] = _stamp(path)
                try:
                    data = read_regular(path, 256_000)
                    secret = contains_secret(data.decode('utf-8'))
                except (ValueError, OSError):
                    raise ValueError(f'{name}: only UTF-8 text of up to 256 KB can be indexed') from None
                if secret:
                    raise ValueError(f'{name}: refusing source with a possible credential')
                dest = scratch / name
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(data)
            _run(engine, scratch, 'extract', '.', '--code-only', '--no-cluster', '--max-workers', '1')
            graph = read_regular(scratch / 'graphify-out' / 'graph.json', _GRAPH_LIMIT)
            if not isinstance(json.loads(graph), dict) or contains_secret(graph.decode('utf-8')):
                raise ValueError('unexpected Graphify output')
            if not _current(workspace, sources):
                raise ValueError('selected code changed during refresh; run refresh again')
            record = json.dumps({'sources': sources, 'graph': graph.decode('utf-8')}, ensure_ascii=False).encode()
            if len(record) > _GRAPH_LIMIT + 100_000:
                raise ValueError('graph exceeds the project storage limit')
            _replace_private_record(fd, _RECORD, record)
        return {'graph': 'current', 'files': len(sources), 'engine_version': _VERSION}
    if opts.file or not opts.term or opts.term.startswith('-') or len(opts.term.encode()) > 240 or not 1 <= opts.budget <= 2000:
        raise ValueError('query requires one short --term and a 1–2000 token budget, without --file')
    if not has_snapshot(project):
        raise ValueError('there is no graph yet; run refresh first')
    if not engine:  # the direct answer: who uses it and what it uses, read from the stored graph
        return lookup(project, {'term': opts.term, 'budget': max(128, opts.budget)})
    with _locked_directory(state, exclusive=False), TemporaryDirectory() as d:
        snapshot = _load(state)
        if not _current(workspace, snapshot['sources']):
            raise ValueError('graph is stale; refresh before querying')
        scratch = Path(d)
        (scratch / 'graph.json').write_text(snapshot['graph'], encoding='utf-8')
        output = _run(engine, scratch, 'query', opts.term, '--budget', str(opts.budget), '--graph', 'graph.json', cap=16_384)
        if not _current(workspace, snapshot['sources']):
            raise ValueError('graph changed during query; refresh before using results')
    return {'graph': 'current', 'token_budget': opts.budget, 'result': output}
