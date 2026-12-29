"""The files of a release: same versions everywhere, same bytes every time, and nothing local inside."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]


class ReleaseTests(unittest.TestCase):
    def build(self, folder):
        done = subprocess.run([sys.executable, str(ROOT / 'scripts/build_release.py'), '--out', folder, '--no-python'], capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr)
        return (Path(folder) / 'SHA256SUMS').read_text()

    def test_two_builds_are_identical_and_carry_the_licence_and_nothing_local(self):
        stray = ROOT / 'config/local.toml'
        self.assertFalse(stray.exists(), 'remove your config/local.toml to run this test')
        with tempfile.TemporaryDirectory() as one, tempfile.TemporaryDirectory() as two:
            self.assertEqual(self.build(one), self.build(two))
            names = {p.name: zipfile.ZipFile(p).namelist() for p in Path(one).glob('*.zip')}
            whole = next(v for k, v in names.items() if k.startswith('ai-venture-factory-v'))
            top = whole[0].split('/')[0]
            for wanted in ('LICENSE', 'NOTICE', 'THIRD_PARTY_NOTICES.md', 'README.md', 'install.sh', 'src/aifactory/cli.py', 'skills/ai-venture-factory/SKILL.md', 'config/company.json'):
                self.assertIn(f'{top}/{wanted}', whole)
            for files in names.values():
                self.assertTrue(any(n.endswith('LICENSE') for n in files))
                self.assertFalse([n for n in files if Path(n).name.lower() in {'changelog.md', 'claude.md'}])
                self.assertFalse([n for n in files if '__pycache__' in n or 'node_modules' in n or n.endswith(('.pyc', 'component.json', 'local.toml', '.env')) or n.startswith(('/', '..'))])
            script = zipfile.ZipFile(next(Path(one).glob('ai-venture-factory-v*.zip'))).getinfo(f'{top}/install.sh')
            self.assertTrue(script.external_attr >> 16 & 0o100)


if __name__ == '__main__':
    unittest.main()
