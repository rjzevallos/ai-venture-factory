"""The recommendation of models by the accounts of each person. No account, server or model is used."""
import contextlib
import io
from pathlib import Path
import tempfile
import tomllib
import unittest
from unittest.mock import patch

from aifactory import advice, cli, profiles, settings

NOTHING = {'claude': True, 'anthropic': False, 'openai': False, 'codex': False, 'servers': {}}
CLAUDE = 'claude-cli:claude-opus-5-6'


def advised(**have):
    return advice.advise({**NOTHING, **have})


class AdviceTests(unittest.TestCase):
    def test_each_person_gets_the_roles_that_their_accounts_allow(self):
        qwen = {'lmstudio': ['text-embedding-x', 'qwen4-35b-a3b']}
        gpt = 'openai:gpt-6.2-sol'
        for have, worker, coder, fallback in (({}, CLAUDE, None, None), ({'openai': True}, gpt, None, None), ({'servers': qwen}, CLAUDE, 'lmstudio:qwen4-35b-a3b', CLAUDE),
                                              ({'openai': True, 'servers': qwen}, gpt, 'lmstudio:qwen4-35b-a3b', gpt), ({'servers': {'mine': ['gpt-6.2-sol']}}, 'mine:gpt-6.2-sol', None, None),
                                              ({'servers': {'mine': ['gpt-6.2-sol', 'qwen4-35b']}}, 'mine:gpt-6.2-sol', 'mine:qwen4-35b', 'mine:gpt-6.2-sol'),
                                              ({'servers': {'ollama': ['qwen3:14b', 'qwen3-coder:30b']}}, CLAUDE, 'ollama:qwen3-coder:30b', CLAUDE)):
            with self.subTest(have=have):
                got = advised(**have)['profile']
                self.assertEqual((got['director'], got['worker'], got.get('coder'), got['evaluator'], got.get('fallback')), (CLAUDE, worker, coder, CLAUDE, fallback))
        self.assertEqual(advised(claude=False, anthropic=True)['profile']['director'], 'anthropic:claude-opus-5-6')

    def test_it_says_what_an_account_cannot_do(self):
        self.assertIsNone(advised(claude=False, openai=True)['profile'])
        self.assertIn('sign in there', ' '.join(advised(claude=False)['notes']))
        self.assertIn('cannot pay for the employees', ' '.join(advised(codex=True)['notes']))
        self.assertIn('Try one sample', ' '.join(advised(servers={'ollama': ['qwen2.5:7b']})['notes'])); self.assertNotIn('Try one sample', ' '.join(advised(servers={'ollama': ['qwen4:35b']})['notes']))
        small = advised(servers={'ollama': ['qwen2.5:1.5b']})
        self.assertEqual(small['profile']['worker'], CLAUDE); self.assertIn('too small', ' '.join(small['notes']))
        self.assertIn('you pay for each use', ' '.join(advised(openai=True)['notes']))

    def test_looking_never_reads_or_repeats_a_key(self):
        asked = []
        have = advice.look(True, models=lambda *args: asked.append(args), environ={'OPENAI_API_KEY': 'synthetic-value'}, which=lambda name: None)
        self.assertEqual((have['openai'], have['anthropic'], have['servers']), (True, False, {}))
        self.assertNotIn('synthetic-value', repr((have, asked, advice.advise(have))))
        self.assertTrue(all(address.startswith('http://127.0.0.1:') for _, address, *_ in asked), asked)

    def test_the_configuration_keeps_everything_else_and_can_be_written_twice(self):
        first = advised(servers={'lmstudio': ['qwen4-35b']})['profile']
        old = cli._CONFIG.format(home='/x', autonomy='ask') + '\n[limits]\nconcurrency = 2\n'
        new = advice.written(old, first)
        data = tomllib.loads(new)
        self.assertEqual((data['profile'], data['profiles']['recommended']['coder'], data['limits'], data['home']), ('recommended', 'lmstudio:qwen4-35b', {'concurrency': 2}, '/x'))
        self.assertEqual(data['providers']['lmstudio']['base_url'], 'http://127.0.0.1:1234/v1')
        again = tomllib.loads(advice.written(new, advised(openai=True)['profile']))
        self.assertEqual((again['profiles']['recommended']['worker'], 'providers' in again), ('openai:gpt-6.2-sol', False))
        mine = tomllib.loads(advice.written('profile = "own"\n[profiles.own]\ndirector = "a:b"\nworker = "a:b"\n', first))
        self.assertEqual((mine['profile'], mine['profiles']['own']['worker']), ('recommended', 'a:b'))
        with patch.object(settings, 'PROFILES', data['profiles']), patch.object(settings, 'PROVIDERS', data['providers']), patch.object(settings, 'PROFILE', 'recommended'):
            self.assertEqual(profiles._catalogue()['default'], 'recommended')  # the program accepts what it recommends

    def test_nothing_is_written_until_the_person_says_so(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'config.toml'; path.write_text('home = "/x"\n')
            have = {**NOTHING, 'openai': True}
            with patch.object(advice, 'look', return_value=have), patch.object(settings, 'config_path', return_value=path), patch.object(cli, '_login', return_value=(True, '')), \
                    contextlib.redirect_stdout(io.StringIO()) as said:
                self.assertEqual(cli.main(['providers', '--recommend']), 0)
                self.assertEqual(path.read_text(), 'home = "/x"\n'); self.assertIn('--recommend --apply', said.getvalue())
                self.assertEqual(cli.main(['providers', '--recommend', '--apply']), 0)
            self.assertEqual(tomllib.loads(path.read_text())['profile'], 'recommended')
            self.assertEqual(path.with_name('config.toml.before-recommended').read_text(), 'home = "/x"\n')


if __name__ == '__main__':
    unittest.main()
