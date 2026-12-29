"""The public skills: valid on their own, and the same texts that the employees of the runtime use."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from aifactory import company

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / 'skills'
sys.path.insert(0, str(ROOT / 'scripts'))
import validate_skills  # noqa: E402


def script(name, *args, cwd=None, text=''):
    path = next(SKILLS.glob(f'*/scripts/{name}'))
    done = subprocess.run([sys.executable, '-I', '-B', str(path), *map(str, args)], cwd=cwd, input=text, capture_output=True, text=True, timeout=30)
    return done.returncode, done.stdout + done.stderr


class CollectionTests(unittest.TestCase):
    def test_every_skill_follows_the_standard(self):
        folders = [p for p in SKILLS.iterdir() if p.is_dir()]
        self.assertIn('graphify', {folder.name for folder in folders})
        for folder in folders:
            self.assertEqual(validate_skills.check(folder), [], folder.name)

    def test_the_validator_finds_what_it_should(self):
        with tempfile.TemporaryDirectory() as scratch:
            folder = Path(scratch) / 'sample'; shutil.copytree(SKILLS / 'factory-startup', folder)
            good = (folder / 'SKILL.md').read_text().replace('name: factory-startup', 'name: sample')
            (folder / 'SKILL.md').write_text(good); self.assertEqual(validate_skills.check(folder), [])
            for bad in (good.replace('name: sample', 'name: Sample'), good.replace('license:', 'tools:'), good.replace('## Output', '## Result'),
                        good + '\n[x](missing.md)\n', good + '\n[x](../other/SKILL.md)\n', good.replace('description: ', 'description: Note: '), good[4:],
                        good.replace('description: ', 'description: "'), good.replace('license:', 'name: sample\nlicense:'), good.replace('description: ', 'description: - '),
                        good + '\nSee `references/nothing.md`.\n', good + '\n[x]\n\n[x]: nothing.md\n', good.replace('license: Apache-2.0', 'license: Apache-2.0\ncompatibility:\n  a: b')):
                (folder / 'SKILL.md').write_text(bad); self.assertTrue(validate_skills.check(folder), bad[:60])

    def test_the_employees_use_these_same_texts_and_nobody_lacks_one(self):
        data = company.load()
        for sid, result in company.verify_skills(data).items():
            self.assertEqual((result['status'], result['license_file']), ('verified', 'present'), sid)
            self.assertTrue(data['skills'][sid]['path'].startswith('skills/'))
        used = {s for p in company.staff(data) for s in company.effective_skills(data, p)}
        self.assertEqual(used, set(data['skills'])); self.assertTrue(all(p['skills'] for p in company.staff(data)))


class ScriptTests(unittest.TestCase):
    def test_scores_name_blocked_options_and_a_fragile_winner(self):
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / 'm.json'
            options = [{'name': 'A', 'scores': {'x': 5, 'y': 2}}, {'name': 'B', 'scores': {'x': 2, 'y': 5}}, {'name': 'C', 'scores': {'x': 5, 'y': 5}, 'blocked': 'licence'}]
            path.write_text(json.dumps({'weights': {'x': 60, 'y': 40}, 'options': options}))
            code, out = script('score.py', path)
            self.assertEqual(code, 0); self.assertIn('blocked  C: licence', out); self.assertIn('Winner: A. Fragile: B wins', out)
            path.write_text(json.dumps({'weights': {'x': 1}, 'options': options[:2]})); self.assertIn('at least three', script('score.py', path)[1])
            options[0]['scores'], options[1]['scores'] = {'x': 5, 'y': 5}, {'x': 5, 'y': 5}
            path.write_text(json.dumps({'weights': {'x': 60, 'y': 40}, 'options': options})); self.assertIn('Tie between', script('score.py', path)[1])
            path.write_text('{"weights": [1], "options": [{}, {}, {}]}'); self.assertNotIn('Traceback', script('score.py', path)[1])

    def test_memory_belongs_to_one_folder_and_refuses_credentials(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            self.assertEqual(script('memory.py', 'save', 'Engine', '--topic', 'tech', cwd=a, text='Godot')[0], 0)
            script('memory.py', 'save', 'Engine', '--topic', 'tech', cwd=a, text='Unity, because the owner has a licence')
            code, out = script('memory.py', 'search', 'engine', cwd=a)
            self.assertIn('Unity', out); self.assertNotIn('Godot', out)
            self.assertIn('no notes', script('memory.py', 'list', cwd=b)[1])
            for secret in ('password = "abcdefgh1234"', 'AWS_SECRET_ACCESS_KEY=abcdefgh1234', 'postgres://user:abcdefgh1234@host/db', '{"password": "abcdefgh1234"}'):
                self.assertEqual(script('memory.py', 'save', 'x', cwd=a, text=secret)[0], 1, secret)
            self.assertNotIn('abcdefgh', (Path(a) / '.factory/memory.jsonl').read_text())
            (Path(b) / '.factory').symlink_to(Path(a) / '.factory'); self.assertEqual(script('memory.py', 'list', cwd=b)[0], 1)

    def test_a_report_with_loose_ends_is_not_accepted(self):
        with tempfile.TemporaryDirectory() as scratch:
            path = Path(scratch) / 'r.html'
            template = next(SKILLS.glob('*/assets/report.html')).read_text()
            path.write_text(template); self.assertIn('filler text: REPLACE', script('check_report.py', path)[1])
            good = template.replace('REPLACE', 'Done'); path.write_text(good); self.assertEqual(script('check_report.py', path)[0], 0)
            for bad, said in ((good.replace('</main>', '<img src="https://example.com/x.png" alt=""></main>'), 'loaded from the network'),
                              (good.replace('</main>', '<a href="#nowhere">x</a></main>'), 'broken anchor'), (good.replace(' lang="en"', ''), 'lang'),
                              (good.replace('</style>', 'body{background:url(missing.png)}</style>'), 'missing file'),
                              (good.replace('</main>', '<img srcset="https://example.com/x.png 2x" alt=""></main>'), 'loaded from the network'), (good.replace('</main>', '<img src="/etc/hostname" alt=""></main>'), 'absolute path'),
                              (good.replace('</main>', '<p style="background:url(//example.com/a)">x</p></main>'), 'loaded from the network'), (good.replace('</main>', '<script>fetch("/x")</script></main>'), 'script of the page uses the network')):
                path.write_text(bad); code, out = script('check_report.py', path)
                self.assertEqual(code, 1); self.assertIn(said, out)

    def test_an_incomplete_ranking_says_so(self):
        import importlib.util
        import io
        import urllib.error
        spec = importlib.util.spec_from_file_location('rank_repos', next(SKILLS.glob('*/scripts/rank_repos.py'))); rank = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(rank)

        def answer(request, timeout):
            if request.full_url.endswith('a/limited'):
                raise urllib.error.HTTPError(request.full_url, 403, 'x', {}, None)
            stars = {'a/small': 3, 'a/big': 900}[request.full_url.removeprefix(rank.API)]
            return io.BytesIO(json.dumps({'full_name': request.full_url.removeprefix(rank.API), 'stargazers_count': stars, 'license': None}).encode())
        with patch.object(rank, 'read', lambda name, real=rank.read: real(name, answer)), patch('sys.stdout', new_callable=io.StringIO) as out, patch('sys.stderr', new_callable=io.StringIO) as error:
            self.assertEqual(rank.main(['a/small', 'https://github.com/a/big', 'a/limited']), 1)
        self.assertLess(out.getvalue().index('a/big'), out.getvalue().index('a/small')); self.assertIn('UNKNOWN: limit of requests', out.getvalue())
        self.assertIn('INCOMPLETE ranking: 1 of 3', error.getvalue())


if __name__ == '__main__':
    unittest.main()
