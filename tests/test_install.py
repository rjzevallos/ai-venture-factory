"""install.sh, update and uninstall in an empty home. Nothing outside it may change and no project may be lost."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class InstallTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(); self.addCleanup(scratch.cleanup)
        self.home = Path(scratch.name).resolve() / 'home'; self.home.mkdir()
        self.source = Path(scratch.name).resolve() / 'source'
        shutil.copytree(ROOT, self.source, ignore=shutil.ignore_patterns('.git', 'node_modules', '__pycache__', 'tests', 'docs', 'examples', 'dist'))
        claude = self.home / '.claude'; claude.mkdir(); (claude / 'settings.json').write_text('{"theme": "mine"}')
        self.env = {'HOME': str(self.home), 'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8'}
        self.app = self.home / '.local/share/ai-venture-factory/app'
        self.command = self.home / '.local/bin/aifactory'

    def sh(self, *argv, code=0, cwd=None):
        done = subprocess.run([str(a) for a in argv], env=self.env, cwd=cwd or self.home, capture_output=True, text=True, timeout=90)
        self.assertEqual(done.returncode, code, done.stdout + done.stderr)
        return done.stdout + done.stderr

    def install(self, *options, code=0):
        return self.sh('bash', self.source / 'install.sh', *options, code=code)

    def test_install_use_update_and_uninstall_keep_the_projects(self):
        out = self.install()
        self.assertIn('aifactory 0.1.0-alpha.1', out); self.assertIn('Autonomy: ask', out); self.assertIn('Add ', out)  # the command is not in PATH here
        project = json.loads(self.sh(self.command, 'new', 'A fictional tea shop for cyclists', '--no-start'))
        self.assertTrue(Path(project['path']).is_relative_to(self.home / 'ai-venture-factory'))
        self.assertIn('Marketing', self.sh(self.command, 'departments'))
        self.assertTrue((self.app / 'aifactory/_data/skills/ponytail/LICENSE').is_file())
        snapshot = json.loads((Path(project['path']) / 'skills/company.json').read_text())
        self.assertEqual(snapshot['skills']['factory/ponytail']['license'], 'MIT')
        for name in ('graphify', 'elephant-goldfish', 'agent-reach', 'omniroute'):
            self.assertTrue((self.app / 'aifactory/_data/skills' / name / 'SKILL.md').is_file(), name)
            self.assertEqual(len(snapshot['skills'][f'factory/{name}']['version']), 40)
        config = self.home / '.config/ai-venture-factory/config.toml'
        config.write_text(config.read_text() + '# my note\n'); note = Path(project['path']) / 'mine.txt'; note.write_text('kept')

        shutil.rmtree(self.source / 'skills/factory-marketing'); (self.source / 'src/aifactory/cli.py').write_text(
            (self.source / 'src/aifactory/cli.py').read_text().replace("VERSION = '0.1.0-alpha.1'", "VERSION = '0.1.0-alpha.2'"))
        self.assertIn('aifactory 0.1.0-alpha.2', self.sh(self.command, 'update'))
        self.assertFalse((self.app / 'aifactory/_data/skills/factory-marketing').exists())  # nothing of the old version stays
        self.assertIn('# my note', config.read_text()); self.assertIn('A fictional tea shop', self.sh(self.command, 'list'))
        self.assertEqual(self.sh('./factory', 'project_memory', 'search', 'x', cwd=project['path']).strip()[:1], '{')  # older projects use the new version

        foreign = self.home / 'ai-venture-factory/components/mine'; foreign.mkdir(parents=True)
        (self.home / 'ai-venture-factory/components/agent-floor').mkdir()
        self.sh(self.command, 'uninstall')
        self.assertEqual((self.app.exists(), self.command.exists(), foreign.is_dir(), foreign.with_name('agent-floor').exists()), (False, False, True, False))
        self.assertEqual((note.read_text(), config.exists()), ('kept', True))
        self.assertEqual((self.home / '.claude/settings.json').read_text(), '{"theme": "mine"}'); self.assertEqual(len(list((self.home / '.claude').iterdir())), 1)

    def test_a_copy_that_does_not_start_changes_nothing(self):
        self.install()
        (self.source / 'src/aifactory/settings.py').write_text('this is not Python')
        self.assertIn('nothing was changed', self.install(code=1))
        self.assertIn('aifactory 0.1.0-alpha.1', self.sh(self.command, '--version'))
        self.assertEqual([p.name for p in self.app.parent.iterdir()], ['app'])

    def test_what_belongs_to_somebody_else_is_never_replaced(self):
        self.command.parent.mkdir(parents=True); self.command.write_text('#!/bin/sh\necho mine\n')
        self.assertIn('is another program', self.install(code=1)); self.assertIn('mine', self.command.read_text())
        self.command.unlink(); self.app.mkdir(parents=True); (self.app / 'precious').write_text('x')
        self.assertIn('was not made by this installer', self.install(code=1)); self.assertTrue((self.app / 'precious').exists())
        self.assertIn('unknown option', self.install('--force', code=1))

    def test_other_folders_with_spaces_and_no_configuration(self):
        prefix, folder = self.home / 'my programs/factory', self.home / 'my bin'
        self.install('--prefix', prefix, '--bin', folder, '--no-init')
        self.assertFalse((self.home / '.config').exists()); self.assertIn('usage: aifactory', self.sh(folder / 'aifactory', '--help'))
        self.sh(folder / 'aifactory', 'uninstall'); self.assertEqual((prefix.exists(), (folder / 'aifactory').exists()), (False, False))


if __name__ == '__main__':
    unittest.main()
