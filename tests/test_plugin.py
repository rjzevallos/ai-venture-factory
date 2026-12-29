"""The repository is its own Claude Code plugin: one visible skill, nothing else that Claude Code would load, and the installer beside it."""
import json
from pathlib import Path
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]


class PluginTests(unittest.TestCase):
    def setUp(self):
        self.market = json.loads((ROOT / '.claude-plugin' / 'marketplace.json').read_text())
        self.plugin, = self.market['plugins']

    def test_the_plugin_is_this_repository_at_the_version_of_the_program(self):
        self.assertEqual(self.plugin['source'], './')
        self.assertEqual(self.plugin['version'], tomllib.loads((ROOT / 'pyproject.toml').read_text())['project']['version'])
        readme = (ROOT / 'README.md').read_text()
        self.assertIn(f"/plugin install {self.plugin['name']} --marketplace", readme)

    def test_it_only_adds_the_main_skill_to_the_sessions_of_a_person(self):
        self.assertEqual((self.plugin['strict'], self.plugin['skills']), (False, ['./skills/ai-venture-factory']))
        for name in ('commands', 'agents', 'hooks', 'output-styles', 'workflows', 'monitors', 'themes', 'bin', '.mcp.json', '.lsp.json', 'settings.json', 'SKILL.md',
                     '.claude-plugin/plugin.json'):
            self.assertFalse((ROOT / name).exists(), f'{name} would be loaded in every session')
        self.assertFalse({'commands', 'agents', 'hooks', 'mcpServers', 'lspServers'} & set(self.plugin))

    def test_the_skill_finds_the_installer_from_its_own_folder(self):
        folder = ROOT / 'skills' / 'ai-venture-factory'
        text = (folder / 'SKILL.md').read_text()
        for name in ('../../install.sh', '../../src/aifactory/cli.py', '../../pyproject.toml'):
            self.assertIn(name, text)
            self.assertTrue((folder / name).is_file(), name)
        self.assertIn('aifactory new --no-start', text)
        self.assertLess(text.index('(#update-the-runtime)'), text.index('(#open-the-company)'))  # an old program is seen before it is used


if __name__ == '__main__':
    unittest.main()
