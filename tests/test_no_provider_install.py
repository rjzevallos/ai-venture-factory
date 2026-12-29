"""Exercise the installed Factory without launching a model or a Director host."""

import json
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class NoProviderInstallTests(unittest.TestCase):
    def test_synthetic_project_and_mcp_without_any_provider(self):
        with tempfile.TemporaryDirectory() as d:
            home = Path(d)
            env = {'HOME': d, 'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8'}

            def run(args, *, extra=None, **options):
                done = subprocess.run(args, cwd=home, env={**env, **(extra or {})}, capture_output=True,
                                      text=True, timeout=30, **options)
                self.assertEqual(done.returncode, 0, done.stderr)
                return done.stdout

            run(['bash', str(ROOT / 'install.sh')])
            factory = home / '.local/bin/aifactory'
            project = json.loads(run([factory, 'new', '--no-start', 'A fictional tool that catalogues paper samples']))
            project_id, work = project['id'], Path(project['path'])
            run([factory, 'run', project_id, 'venture', 'new', '--idea', 'A synthetic collection of paper samples'])
            [venture] = json.loads(run([factory, 'run', project_id, 'venture', 'list']))
            self.assertEqual(venture['stage'], 'created')
            state = json.loads((work / 'ventures' / venture['slug'] / 'venture.json').read_text())
            self.assertEqual(state['idea'], 'A synthetic collection of paper samples')
            run([factory, 'quality', project_id])
            self.assertTrue((work / 'quality.html').is_file())
            catalog = json.loads((work / 'skills/company.json').read_text())['skills']
            self.assertTrue({'factory/ponytail', 'factory/graphify', 'factory/elephant-goldfish', 'factory/omniroute'} <= set(catalog))

            app = home / '.local/share/ai-venture-factory/app'
            installed_skills = app / 'aifactory/_data/skills'
            packaged = sorted((ROOT / 'skills').glob('*/SKILL.md'))
            self.assertTrue(packaged)
            self.assertEqual({path.parent.name for path in packaged},
                             {path.parent.name for path in installed_skills.glob('*/SKILL.md')})
            for path in packaged:
                self.assertEqual((installed_skills / path.relative_to(ROOT / 'skills')).read_bytes(), path.read_bytes())
            frames = [
                {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2024-11-05',
                 'capabilities': {}, 'clientInfo': {'name': 'offline-install-test', 'version': '1'}}},
                {'jsonrpc': '2.0', 'method': 'notifications/initialized'},
                {'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'},
                {'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call', 'params': {'name': 'company_hr', 'arguments': {'action': 'guide'}}},
            ]
            output = run(['/usr/bin/python3', '-I', '-B', '-c',
                          'import sys; sys.path.insert(0,sys.argv.pop(1)); from aifactory.mcp_server import main; main()',
                          str(app), '--project', project_id], input=''.join(json.dumps(frame) + '\n' for frame in frames))
            rows = {row['id']: row for row in map(json.loads, output.splitlines())}
            self.assertEqual({tool['name'] for tool in rows[2]['result']['tools']}, {'run_workflow', 'company_hr', 'company_skills'})
            self.assertNotIn('error', rows[3])
            self.assertFalse(rows[3]['result'].get('isError', False))
