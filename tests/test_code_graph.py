from contextlib import redirect_stderr, redirect_stdout
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from aifactory import cli, code_graph, mcp_server, projects


class CodeGraphTests(unittest.TestCase):
    def test_scoped_update_query_and_invalidation(self):
        with TemporaryDirectory() as d, TemporaryDirectory() as installed:
            root, engine = Path(d), Path(installed)
            dist = engine / 'graphifyy-0.9.133.dist-info'
            dist.mkdir(parents=True)
            (dist / 'METADATA').write_text('Name: graphifyy\nVersion: 0.9.133\n')
            (engine / 'graphify').mkdir()
            (engine / 'graphify/__main__.py').write_text('''
import os, pathlib, sys
args = sys.argv[1:]
# The real engine starts itself again, outside the admitted tree, unless the seed is already fixed.
assert os.environ['PYTHONHASHSEED'] == '0' and not sys.flags.hash_randomization
assert not {'', '.', '/work'} & set(sys.path)
assert not pathlib.Path('/etc/passwd').exists()
assert not pathlib.Path('/work/corporate.py').exists()
if args[0] == 'extract':
    assert '--code-only' in args
    assert pathlib.Path('source.py').is_file()
    graph = pathlib.Path('graphify-out/graph.json')
    graph.parent.mkdir()
    graph.write_text('{"nodes":[{"id":"source","label":"source","source_file":"source.py","source_location":"L1"}]}')
elif args[0] == 'query':
    assert '--budget' in args and pathlib.Path('graph.json').is_file()
    if args[1] == 'nothing':
        print('No matching nodes found.')  # words and exit code of the real engine
        raise SystemExit(4)
    print('NODE source [src=source.py loc=L1]')
else:
    raise SystemExit(2)
''')
            with patch.object(cli.settings, 'HOME', root), patch.object(projects, 'MASTER', root), patch.dict(os.environ, {'FACTORY_SESSION': ''}):
                project = projects.create(root, profile='codex')
                other = projects.create(root, profile='codex')
                (project.root / 'source.py').write_text('def source():\n    return 1\n')
                (project.root / 'corporate.py').write_text('password = "synthetic credential"\n')
                (project.root / 'alias.py').symlink_to(project.root / 'source.py')
                with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
                    self.assertEqual(cli.main(['code-graph', project.id, 'status']), 0)
                    self.assertEqual(cli.main(['code-graph', project.id, 'query', '--engine', str(engine), '--term', 'source']), 2)
                self.assertEqual(json.loads(out.getvalue())['graph'], 'missing')
                self.assertIn('run refresh first', err.getvalue())
                for invalid in ('corporate.py', 'alias.py', '../outside.py'):
                    with self.subTest(path=invalid):
                        self.assertEqual(cli.main(['code-graph', project.id, 'refresh', '--engine', str(engine), '--file', invalid]), 2)
                self.assertEqual(cli.main(['code-graph', project.id, 'refresh', '--engine', str(engine), '--file', 'source.py']), 0)
                self.assertEqual(cli.main(['code-graph', project.id, 'query', '--engine', str(engine), '--term', 'source']), 0)
                with redirect_stdout(io.StringIO()) as out:
                    self.assertEqual(cli.main(['code-graph', project.id, 'query', '--engine', str(engine), '--term', 'nothing']), 0)
                self.assertIn('No matching nodes', json.loads(out.getvalue())['result'])
                (project.root / 'latin.py').write_bytes(b'x = "\xe9"\n')
                for name in ('a file.py', 'my-token.py', 'latin.py', 'missing.py'):
                    with self.subTest(name=name), redirect_stderr(io.StringIO()) as err:
                        self.assertEqual(cli.main(['code-graph', project.id, 'refresh', '--engine', str(engine), '--file', 'source.py', '--file', name]), 2)
                        self.assertIn(name, err.getvalue())
                with redirect_stdout(io.StringIO()) as out:  # without the engine: from the stored graph
                    self.assertEqual(cli.main(['code-graph', project.id, 'query', '--term', 'source']), 0)
                self.assertEqual(json.loads(out.getvalue())['nodes'][0]['file'], 'source.py')
                tools = mcp_server.handlers(project, codex=True)
                view = tools['factory_code_graph'][1]({'term': 'source', 'budget': 300})
                self.assertEqual(view['nodes'][0]['file'], 'source.py')
                self.assertNotIn('factory_code_graph', mcp_server.handlers(other, codex=True))
                self.assertEqual(cli.main(['code-graph', other.id, 'query', '--engine', str(engine), '--term', 'source']), 2)
                (project.root / 'source.py').unlink()
                self.assertEqual(cli.main(['code-graph', project.id, 'query', '--engine', str(engine), '--term', 'source']), 2)

    def test_a_question_about_dependencies_is_answered_whole_and_within_its_budget(self):
        with TemporaryDirectory() as d, patch.object(projects, 'MASTER', Path(d)), patch.dict(os.environ, {'FACTORY_SESSION': ''}):
            project = projects.create(Path(d), profile='codex')
            names = ['store.py', *(f'user{n}.py' for n in range(30))]
            for name in names:
                (project.root / name).write_text('x = 1\n')
            nodes = [{'id': 'save', 'label': 'save()', 'source_file': 'store.py', 'source_location': 'L3'}, {'id': 'autosave', 'label': 'autosave()', 'source_file': 'store.py', 'source_location': 'L9'},
                     {'id': 'file', 'label': 'store.py', 'source_file': 'store.py', 'source_location': 'L1'},
                     *({'id': f'u{n}', 'label': f'use{n}()', 'source_file': f'user{n}.py', 'source_location': 'L1'} for n in range(30))]
            edges = [{'source': f'u{n}', 'target': 'save', 'relation': 'calls', 'source_location': f'L{n + 5}'} for n in range(30)] + [
                {'source': 'save', 'target': 'autosave', 'relation': 'calls', 'source_location': 'L4'}, {'source': 'file', 'target': 'save', 'relation': 'contains'}]
            state = project.path('memory', 'code-graph'); state.mkdir(mode=0o700, parents=True)
            sources = {name: code_graph._stamp(project.root / name) for name in names}
            (state / 'snapshot.json').write_text(json.dumps({'sources': sources, 'graph': json.dumps({'nodes': nodes, 'edges': edges})})); (state / 'snapshot.json').chmod(0o600)
            whole = code_graph.lookup(project, {'term': 'save()'})
            self.assertEqual([row['label'] for row in whole['nodes']], ['save()'])  # not autosave
            self.assertEqual((len(whole['nodes'][0]['used_by']), whole['nodes'][0]['used_by']['user7.py'], whole['nodes'][0]['uses'], whole['truncated']),
                             (30, ['use7 L12'], {'store.py': ['autosave L9']}, False))
            short = code_graph.lookup(project, {'term': 'save', 'budget': 128})
            self.assertTrue(short['truncated']); self.assertLessEqual(len(json.dumps(short, ensure_ascii=False)), 4 * 128)
            self.assertEqual(code_graph.lookup(project, {'term': 'store.py'})['nodes'][0]['contains'], ['save'])
            self.assertIn('nothing in the indexed files', code_graph.lookup(project, {'term': 'missing'})['note'])
