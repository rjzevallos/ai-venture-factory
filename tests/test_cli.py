"""The `aifactory` command, the user's configuration and the two permission modes, each in its own empty home."""
import contextlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from aifactory import cli, floor, organization, projects, settings

IDEA = 'Plataforma ficticia para alquilar herramientas de jardin entre vecinos.'
FAKE_CLAUDE = '''#!/bin/sh
if [ "$1" = auth ]; then echo '{"loggedIn": true, "authMethod": "synthetic"}'; exit 0; fi
{ pwd; printf '%s\\n' "$@"; } > "$HOME/launched"
'''


class Home(unittest.TestCase):
    """An empty user account: its own HOME, configuration, projects folder and a stand-in for the Claude Code client."""
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(); self.addCleanup(scratch.cleanup)
        self.home = Path(scratch.name).resolve()
        (self.home / 'bin').mkdir(); fake = self.home / 'bin' / 'claude'
        fake.write_text(FAKE_CLAUDE); fake.chmod(0o755)
        self.env = {'HOME': str(self.home), 'PATH': f'{self.home}/bin:/usr/bin:/bin', 'LANG': 'C.UTF-8',
                    'AIFACTORY_CONFIG': str(self.home / 'config.toml')}

    def configure(self, text=''):
        (self.home / 'config.toml').write_text(text)

    def run_cli(self, *args, code=0, stream=None, **env):
        done = subprocess.run([sys.executable, '-B', '-m', cli.__name__, *args], cwd=settings.CODE, env={**self.env, **env}, capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, code, done.stdout + done.stderr)
        return done.stdout if code == 0 or stream == 'stdout' else done.stderr

    def new(self, *args):
        return json.loads(self.run_cli('new', *args, '--no-start'))


class CommandTests(Home):
    def test_the_founders_criteria_travel_with_a_new_project(self):
        given = self.home / 'mine.md'; given.write_text('The page works without a mouse\n')
        made = self.new('a', 'tea', 'shop', '--criteria', str(given))
        self.assertEqual((Path(made['path']) / 'criteria.md').read_text(), 'The page works without a mouse\n')
        self.assertFalse((Path(self.new('a', 'book', 'shop')['path']) / 'criteria.md').exists())  # as before without the option
        self.assertIn('cannot be read', self.run_cli('new', 'x', 'y', '--criteria', str(self.home / 'none.md'), '--no-start', code=2))
        (self.home / 'empty.md').write_text(' \n')
        self.assertIn('empty', self.run_cli('new', 'x', 'z', '--criteria', str(self.home / 'empty.md'), '--no-start', code=2))

    def test_the_first_minutes_of_a_new_user(self):
        out = self.run_cli('init')
        self.assertNotIn('Configuration kept', out)
        self.assertIn('Autonomy: ask', out); self.assertTrue((self.home / 'ai-venture-factory').is_dir())
        text = (self.home / 'config.toml').read_text()
        self.assertIn('Configuration kept', self.run_cli('init', '--autonomous')); self.assertEqual((self.home / 'config.toml').read_text(), text)  # never rewritten
        self.assertIn('No projects yet', self.run_cli('list'))
        self.assertIn('there are no projects yet', self.run_cli('employees', code=2))
        self.run_cli('new', *IDEA.split())  # also without quotes
        launched = (self.home / 'launched').read_text()
        self.assertIn(IDEA, launched); self.assertNotIn('bypassPermissions', launched)
        self.assertIn('Plataforma ficticia para alquilar', self.run_cli('list'))

    def test_the_everyday_commands_find_a_project_by_id_start_label_folder_or_being_the_only_one(self):
        self.configure()
        first = self.new('--name', 'Garden')
        self.assertTrue(first['path'].startswith(str(self.home / 'ai-venture-factory')))
        for wanted in ([], [first['id']], [first['id'][:-2]], ['garden']):
            self.assertIn('Marketing', self.run_cli('departments', *wanted))
        people = json.loads(self.run_cli('employees', 'garden', '--json'))
        self.assertGreater(len(people['people']), 10)
        self.assertIn('skill', self.run_cli('skills', 'garden'))
        report = Path(self.run_cli('report', 'garden').strip())
        self.assertTrue(report.is_relative_to(first['path'])); self.assertIn('<!doctype html', report.read_text()[:200].lower())
        self.assertEqual(json.loads(self.run_cli('profile', 'garden'))['active'], 'opus')
        self.new('--name', 'Chess')
        self.assertIn('say which project', self.run_cli('departments', code=2)); self.assertIn(first['id'], self.run_cli('departments', 'other', code=2))
        self.assertIn('already a project called', self.run_cli('new', '--name', 'chess', '--no-start', code=2))
        self.run_cli('resume', 'chess')
        self.assertNotEqual((self.home / 'launched').read_text().splitlines()[0], first['path'])
        self.assertIn('venture', self.run_cli('run', 'chess', 'venture', '--', '--help'))

    def test_an_idea_that_nobody_started_goes_in_when_the_project_opens(self):
        self.configure()
        words = 'Quiero crear un juego de mesa ficticio sobre un faro con diez cartas y un final'
        project = self.new(f'\x1b[31m{words}\x1b[0m\n\t')
        listed = self.run_cli('list')
        self.assertNotIn('\x1b', listed); self.assertIn('Quiero crear un juego de mesa', listed)
        self.run_cli('resume', project['id'])
        self.assertIn(words, (self.home / 'launched').read_text())  # every word, not only the ones of the label
        self.run_cli('resume', project['id'])
        self.assertNotIn(words, (self.home / 'launched').read_text())  # said once
        self.assertIn('the idea is empty', self.run_cli('new', '  ', '--no-start', code=2))
        option = json.loads(self.run_cli('new', '--no-start', '--name', 'Dashes', '--', '--dangerous-option', 'a', 'tea', 'shop'))
        self.run_cli('resume', option['id'])
        self.assertEqual((self.home / 'launched').read_text().splitlines()[-1], 'dangerous-option a tea shop')  # said to the Director, not to the program
        self.assertEqual(len(self.run_cli('list').strip().splitlines()), len(listed.strip().splitlines()) + 1)  # nothing was created for the empty one

    def test_opening_a_project_opens_its_office_and_a_broken_office_never_stops_it(self):
        self.configure()
        project = projects.Project(self.home, {'id': 'p-20260101-aaaaaaaa'})
        for error in (floor.FloorError('not installed'), OSError('no node'), RuntimeError('anything')):
            with patch.object(floor, 'open_office', side_effect=error):
                self.assertIsNone(cli._open_office(project))
        with patch.object(floor, 'open_office', return_value='http://127.0.0.1:1/?key=x') as opened, patch.object(cli.os, 'execvpe') as run, \
                patch.object(cli.os, 'chdir'), patch.object(cli, '_claude'), contextlib.redirect_stderr(io.StringIO()) as said, \
                patch.object(projects, 'launch_spec', return_value={'cwd': '/', 'env': {}, 'unset': [], 'argv': ['claude']}):
            cli._launch(project)
            opened.assert_called_once_with(project); run.assert_called_once()
            self.assertNotIn('key=', said.getvalue())  # the session itself shows it, right below the first words
            projects.launch_spec.return_value['clean_env'] = True  # a host without that hook
            cli._launch(project)
        self.assertIn('http://127.0.0.1:1/?key=x', said.getvalue()); self.assertNotIn('already working', said.getvalue())

    def test_a_venture_that_does_not_exist_is_named_with_the_ones_that_do(self):
        self.configure(); project = self.new('--name', 'Garden')
        for command in (['improve', 'garden', 'lamp'], ['build', 'garden', 'Lamp!'], ['reopen', 'garden', 'lamp', '--reason', 'costs are missing']):
            said = self.run_cli(*command, code=2)
            self.assertIn('has no venture called', said); self.assertIn(f'aifactory resume {project["id"]}', said); self.assertNotIn('Traceback', said)

    def test_a_folder_that_cannot_be_written_is_explained(self):
        self.configure(); self.new('--name', 'Garden')
        folder = self.home / 'ai-venture-factory' / 'projects'
        folder.chmod(0o500); self.addCleanup(folder.chmod, 0o700)
        self.assertIn('cannot be written', self.run_cli('doctor', code=1, stream='stdout'))
        said = self.run_cli('new', '--name', 'Chess', '--no-start', code=2)
        self.assertIn('cannot write in', said); self.assertIn('"home" in', said); self.assertNotIn('Errno', said)

    def test_the_report_of_a_new_project_speaks_the_language_of_its_idea(self):
        self.configure(); self.new('Quiero', 'una', 'tienda', 'ficticia', 'para', 'ciclistas')
        self.assertIn('<html lang="es"', Path(self.run_cli('report').strip()).read_text()[:300])

    def test_nothing_is_downloaded_without_a_yes(self):
        self.configure()
        said = self.run_cli('setup', code=1, stream='stdout')
        self.assertIn('registry.npmjs.org', said); self.assertIn('Nothing was downloaded', said); self.assertIn('aifactory setup --yes', said)
        self.assertFalse((self.home / 'ai-venture-factory' / 'components').exists())

    def test_the_company_can_be_checked_from_any_folder(self):
        done = subprocess.run([sys.executable, '-B', '-m', cli.__name__.replace('.cli', '.company'), 'validate'], cwd=self.home, capture_output=True, text=True, timeout=60,
                              env={**self.env, 'PYTHONPATH': str(settings.CODE), 'AIFACTORY_HOME': str(self.home / 'elsewhere')})
        self.assertEqual(done.returncode, 0, done.stderr); self.assertTrue(json.loads(done.stdout)['valid'])

    def test_models_and_missing_keys_are_shown_without_any_value(self):
        self.configure('profile = "mixed"\n[providers.cloud]\ntype = "openai"\n[profiles.mixed]\ndirector = "claude-cli:claude-opus-5-6"\nworker = "cloud:some-model"\n'
                       '[limits]\ngenerations_per_project = 5\n')
        out = self.run_cli('providers')
        self.assertIn('mixed *', out); self.assertIn('NOT SET', out); self.assertIn('generations_per_project 5', out)
        out = self.run_cli('providers', OPENAI_API_KEY='synthetic-value-for-tests')
        self.assertRegex(out, r'cloud +openai +OPENAI_API_KEY +set'); self.assertNotIn('synthetic-value', out)
        done = self.run_cli('providers', '--test', 'mixed', code=1, stream='stdout')
        self.assertRegex(done, r'worker +cloud:some-model +key-missing +export the variable'); self.assertRegex(done, r'director .* not tested')
        self.assertIn('not needed', self.run_cli('login', code=2))

    def test_doctor_says_what_is_missing_and_a_session_cannot_use_the_owner_commands(self):
        self.configure()
        rows = {r['name']: r for r in json.loads(self.run_cli('doctor', '--json'))}
        self.assertTrue(rows['Claude login']['ok']); self.assertEqual(rows['3D office']['need'], 'optional')
        (self.home / 'bin/claude').unlink()
        done = subprocess.run([sys.executable, '-B', '-m', cli.__name__, 'doctor'], cwd=settings.CODE, env=self.env, capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 1); self.assertRegex(done.stdout, r'MISSING +Claude Code')
        self.assertIn('Claude Code is not installed', self.run_cli('new', IDEA, code=2)); self.assertIn('No projects yet', self.run_cli('list'))  # nothing is left behind
        self.assertIn('belongs to you', self.run_cli('new', code=2, FACTORY_SESSION='p-20260101-00000000'))

    def test_an_approval_needs_a_person_at_a_terminal(self):
        self.configure(); made = self.new(); project, project_path = made['id'], made['path']
        shim = subprocess.run(['./factory', 'venture', 'approve', 'x', '--phrase', 'y'], cwd=project_path, env=self.env, capture_output=True, text=True, timeout=60, start_new_session=True)
        self.assertIn('is your decision', shim.stderr)
        for command in (('approve', project, 'x', '--phrase', 'y'), ('run', project, 'venture', 'approve', 'x', '--phrase', 'y'), ('skills', project, '--approve', 'x', '--approval', 'y')):
            done = subprocess.run([sys.executable, '-B', '-m', cli.__name__, *command], cwd=settings.CODE, env=self.env, capture_output=True, text=True, timeout=60, start_new_session=True)
            self.assertEqual(done.returncode, 2); self.assertIn('is your decision', done.stderr)

    def test_update_and_uninstall_refuse_what_they_did_not_install(self):
        self.configure()
        self.assertIn('the source folder of this installation is not here', self.run_cli('update', code=2))
        with patch.object(cli, '_installed', return_value={'source': '/x/.claude/plugins/cache/f/f/1', 'prefix': '/x/p', 'bin': '/x/b'}), \
             self.assertRaisesRegex(cli.CliError, 'claude plugin update ai-venture-factory@ai-venture-factory'):
            cli.update(None)
        project = self.new('--name', 'Kept')
        self.assertIn('package manager', self.run_cli('uninstall', code=2)); self.assertTrue(Path(project['path']).is_dir())


    def test_only_the_files_of_the_program_may_be_linked_by_its_installer(self):
        from aifactory.reporting import validator
        folder = self.home / 'site' / 'config'; folder.mkdir(parents=True)
        (self.home / 'cache').write_text('{}'); (folder / 'profiles.json').hardlink_to(self.home / 'cache')
        with self.assertRaises(ValueError):
            validator.read_regular(folder / 'profiles.json', 100)
        with patch.object(validator, '_PROGRAM', (self.home / 'site').resolve()):
            self.assertEqual(validator.read_regular(folder / 'profiles.json', 100), b'{}')
            (folder / 'link.json').symlink_to(folder / 'profiles.json')
            for bad in (folder / 'link.json', self.home / 'cache', folder / '..' / '..' / 'cache'):
                with self.assertRaises((ValueError, OSError)):
                    validator.read_regular(bad, 100)

    def test_the_quality_dashboard_of_one_project_or_all_of_them(self):
        self.configure(); first = self.new('--name', 'Garden')
        path = Path(self.run_cli('quality', 'garden').strip())
        self.assertEqual(path, Path(first['path']) / 'quality.html'); self.assertIn('Compliance per product', path.read_text())
        self.new('--name', 'Chess')
        every = Path(self.run_cli('quality', '--all').strip())
        self.assertEqual(every, self.home / 'ai-venture-factory' / 'quality.html'); self.assertIn('Garden', every.read_text()); self.assertIn('Chess', every.read_text())
        out = self.home / 'mine.html'
        baseline = self.home / 'baseline.json'
        baseline.write_text(json.dumps({'label': 'Earlier', 'products': {}, 'match': {}}))
        self.assertEqual(self.run_cli('quality', 'chess', '--out', str(out), '--baseline', str(baseline)).strip(), str(out)); self.assertTrue(out.is_file())
        self.assertIn('cannot be read', self.run_cli('quality', 'chess', '--baseline', str(self.home / 'no.json'), code=2))
        self.assertIn('either a project or --all', self.run_cli('quality', 'chess', '--all', code=2))
        self.assertIn('has no venture called', self.run_cli('revert', 'garden', 'lamp', code=2))


class ForwardingTests(unittest.TestCase):
    def forwarded(self, *argv):
        with patch.dict(cli.os.environ, {}, clear=True), patch.object(cli, '_pick', return_value='project'), \
                patch.object(cli, '_venture', side_effect=lambda project, slug: slug), patch.object(cli, '_enter', side_effect=SystemExit(0)) as enter:
            with self.assertRaises(SystemExit):
                cli.main(list(argv))
        return enter.call_args.args

    def test_revert_is_passed_to_venture_like_improve(self):
        self.assertEqual(self.forwarded('improve', 'garden', 'lamp', '--discard-unknown'), ('project', 'venture', ['improve', 'lamp', '--discard-unknown']))
        self.assertEqual(self.forwarded('revert', 'garden', 'lamp'), ('project', 'venture', ['revert', 'lamp']))
        self.assertEqual(self.forwarded('revert', 'garden', 'lamp', '--to', 'first-pass'), ('project', 'venture', ['revert', 'lamp', '--to', 'first-pass']))


    def test_accept_is_passed_to_venture_and_needs_the_founders_terminal(self):
        with patch('aifactory.projects.require_terminal') as terminal:
            self.assertEqual(self.forwarded('accept', 'garden', 'lamp'), ('project', 'venture', ['accept', 'lamp']))
            self.assertEqual(self.forwarded('accept', 'garden', 'lamp', '--note', 'Fine.'), ('project', 'venture', ['accept', 'lamp', '--note', 'Fine.']))
        self.assertEqual(terminal.call_count, 2)
        with patch.dict(cli.os.environ, {'FACTORY_SESSION': 'x'}), contextlib.redirect_stderr(io.StringIO()) as error:
            self.assertEqual(cli.main(['accept', 'garden', 'lamp']), 2)
        self.assertIn('outside the project session', error.getvalue())


class SettingsTests(Home):
    def test_a_wrong_configuration_is_explained_and_never_guessed(self):
        for text, said in (('home = ', 'cannot be read'), ('colour = "x"', 'unknown settings colour'), ('autonomy = "yes"', 'autonomy must be one of ask, autonomous'),
                           ('[providers.x]\ntype = "openai"\napi_key = "abc"', 'never write a key here'), ('[limits]\nconcurrency = -1', 'whole numbers'),
                           ('[providers.x]\ntype = "openai-compatible"', 'write its base_url'), ('profile = "mine"', 'config.toml: the profiles are not valid')):
            self.configure(text)
            done = subprocess.run([sys.executable, '-B', '-m', cli.__name__, 'providers'], cwd=settings.CODE, env=self.env, capture_output=True, text=True, timeout=60)
            self.assertNotEqual(done.returncode, 0); self.assertIn(said, done.stderr); self.assertNotIn('Traceback', done.stderr)

    def test_the_environment_wins_over_the_file_for_the_projects_folder(self):
        self.configure(f'home = "{self.home}/one"')
        self.assertIn(f'{self.home}/one', self.new()['path'])
        self.assertIn(f'{self.home}/two', json.loads(self.run_cli('new', '--no-start', AIFACTORY_HOME=f'{self.home}/two'))['path'])


class InterruptionTests(unittest.TestCase):
    def test_stopping_the_work_says_what_to_do_and_shows_no_internal_error(self):
        with patch.object(cli, '_pick'), patch.object(cli, '_venture', return_value='v'), patch.object(cli, '_enter', side_effect=KeyboardInterrupt), \
                contextlib.redirect_stderr(io.StringIO()) as said:
            self.assertEqual(cli.main(['work', 'p', 'v']), 130)
        self.assertIn('repeat the command', said.getvalue())


class PermissionTests(unittest.TestCase):
    def specs(self, autonomy):
        scratch = tempfile.TemporaryDirectory(); self.addCleanup(scratch.cleanup)
        master = Path(scratch.name).resolve() / 'factory'; master.mkdir()
        with patch.object(settings, 'AUTONOMY', autonomy):
            project = projects.create(master, label='A', profile='opus')
            spec = projects.launch_spec(project, master, shared_login=True)
        argv = spec['argv']
        return project, argv[argv.index('--permission-mode') + 1], json.loads(argv[argv.index('--settings') + 1]), json.loads((project.root / '.claude/settings.json').read_text()), spec

    def test_by_default_claude_code_asks_and_nothing_is_switched_off(self):
        project, mode, operator, own, spec = self.specs('ask')
        self.assertEqual(mode, 'default')
        for value in (operator, own):
            self.assertNotIn('sandbox', value); self.assertNotIn('skipDangerousModePermissionPrompt', value); self.assertNotIn('denyInsteadOfPrompting', value['permissions'])
        # Only the factory's own tools, and the one folder where the Director leaves what it gives them.
        self.assertEqual(operator['permissions']['allow'], ['Bash(./factory:*)', f'mcp__{projects.SERVER}', f'Edit(/{project.root}/drafts/**)'])
        self.assertTrue(project.path('drafts').is_dir())
        # Claude Code stops to ask about JSON inside a command, even one that is allowed beforehand.
        guides = organization.guide() + ''.join((project.root / '.claude' / 'commands' / name).read_text() for name in ('venture.md', 'hr.md'))
        self.assertNotIn("<<'JSON'", guides)
        self.assertIn('< drafts/', guides)
        self.assertFalse((project.root / '.claude-home/.claude.json').exists())  # the trust question stays with the user
        self.assertNotIn('CLAUDE_CONFIG_DIR', spec['env'])

    def test_autonomy_is_complete_only_when_the_user_chose_it_and_publishing_stays_guarded_in_both(self):
        _, mode, operator, own, _ = self.specs('autonomous')
        self.assertEqual((mode, operator['sandbox'], own['sandbox']), ('bypassPermissions', {'enabled': False}, {'enabled': False}))
        for autonomy in ('ask', 'autonomous'):
            hooks = json.dumps(self.specs(autonomy)[2]['hooks'])
            self.assertIn('publication_guard', hooks)


class ServerTests(Home):
    """The project's MCP server as Claude Code starts it: a separate process and one JSON line per message."""
    def talk(self, *messages, project=None):
        argv = settings.start('mcp_server', '--project', project or self.project)
        lines = [m if isinstance(m, bytes) else json.dumps({'jsonrpc': '2.0', **m}).encode() for m in messages]
        done = subprocess.run(argv, input=b'\n'.join(lines) + b'\n', env={**self.env, 'UNRELATED_TOKEN': 'x'}, capture_output=True, timeout=60)
        return done, [json.loads(line) for line in done.stdout.splitlines()]

    def setUp(self):
        super().setUp(); self.configure(); self.project = self.new()['id']

    START = ({'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2025-06-18'}}, {'method': 'notifications/initialized'})

    def call(self, name, arguments, **more):
        return {'id': 9, 'method': 'tools/call', 'params': {'name': name, 'arguments': arguments, **more}}

    def test_the_session_gets_three_tools_bound_to_its_project(self):
        done, out = self.talk(*self.START, {'id': 2, 'method': 'tools/list'}, self.call('company_hr', {'action': 'team'}))
        self.assertEqual(done.stderr, b''); self.assertEqual(out[0]['result']['protocolVersion'], '2025-06-18')
        self.assertEqual([t['name'] for t in out[1]['result']['tools']], ['run_workflow', 'company_skills', 'company_hr'])
        self.assertIn('people', json.loads(out[2]['result']['content'][0]['text']))

    def test_bad_messages_get_an_error_and_the_server_goes_on(self):
        _, out = self.talk({'id': 5, 'method': 'tools/list'}, *self.START, b'not json', b'{"jsonrpc":"2.0","id":1,"id":2,"method":"ping"}', b'x' * 60_000,
                           self.call('shell', {}), self.call('company_hr', {'action': 'team', 'project': 'other'}), self.call('company_skills', {'action': 'acquire'}), {'id': 'z', 'method': 'ping'})
        self.assertEqual([r.get('error', {}).get('code') for r in out], [-32600, None, -32700, -32700, -32700, -32602, -32602, -32602, None])
        self.assertEqual(out[-1], {'jsonrpc': '2.0', 'id': 'z', 'result': {}})

    def test_another_project_cannot_be_named(self):
        for bad in ('../x', 'latest', 'p-20260101-00000000'):
            done, out = self.talk(*self.START, project=bad)
            self.assertNotEqual(done.returncode, 0); self.assertEqual(out, [])


if __name__ == '__main__':
    unittest.main()
