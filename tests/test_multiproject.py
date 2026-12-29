"""Mandatory multi-project isolation tests with synthetic projects A and B (mocked Swift only)."""
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from aifactory import company, local_workflow, profiles, project_memory, project_skills, projects, venture
from aifactory.adapters.strata import StrataAdapter
from aifactory.authorization import authorize

from tests.test_venture import SOURCES, reply

IDEA_A = 'Servicio ficticio ALFA de reservas para clubes de ajedrez con recordatorios automaticos.'
IDEA_B = 'Plataforma ficticia BETA para alquilar herramientas de jardin entre vecinos del barrio.'
SECRET_A = 'ALFA-only roadmap note ZX-41'


class MultiProjectTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory(); self.addCleanup(scratch.cleanup)
        self.master = Path(os.path.realpath(scratch.name)) / 'ai-venture-factory'
        self.master.mkdir()
        guard = patch('aifactory.adapters.strata._SHARED_ROOT', self.master / 'shared-infra')
        guard.start(); self.addCleanup(guard.stop)
        # The mocked transport is Swift's, so A and B are `local`; the default profile has its own tests.
        self.a = projects.create(self.master, label='A', profile='local')
        self.b = projects.create(self.master, label='B', profile='local')
        self.wa, self.wb = self.a.workspace(), self.b.workspace()

    def venture(self, ws, idea):
        slug = venture.create(ws, idea)['slug']
        venture.add_evidence(ws, slug, SOURCES)
        with patch.object(StrataAdapter, '_chat', autospec=True, side_effect=reply):
            venture.run(ws, slug, simulated=True)
        venture.collect(ws, slug, simulated=True)
        return slug

    def test_unique_ids_private_workspaces_and_explicit_resume(self):
        self.assertNotEqual(self.a.id, self.b.id)
        self.assertRegex(self.a.id, r'^p-\d{8}-[0-9a-f]{8}$')
        self.assertEqual(self.a.root.parent, self.master / 'projects')
        self.assertEqual(self.a.root.stat().st_mode & 0o777, 0o700)
        self.assertEqual(projects.open_project(self.a.id, self.master).root, self.a.root)
        for bad in ('latest', '', '../' + self.a.id, self.a.id + '/..'):
            with self.assertRaises(projects.ProjectError):
                projects.open_project(bad, self.master)
        self.assertEqual(projects.active(self.b.root / 'ventures', self.master).id, self.b.id)
        self.assertIsNone(projects.active(self.master, self.master))

    def test_factory_refuses_operations_outside_its_root(self):
        with tempfile.TemporaryDirectory() as outside:
            with self.assertRaises(projects.ProjectError):
                projects.require_inside(outside, self.master)
            with self.assertRaises(venture.VentureError):
                venture.cli_workspace(cwd=outside, master=self.master)
        with self.assertRaisesRegex(venture.VentureError, 'project folder'):
            venture.cli_workspace(cwd=self.master, master=self.master)
        with self.assertRaisesRegex(venture.VentureError, 'not allowed inside a project'):
            venture.cli_workspace(legacy=True, cwd=self.a.root, master=self.master)
        self.assertEqual(venture.cli_workspace(cwd=self.a.root / 'ventures', master=self.master).root, self.a.root)
        link = self.master / 'escape'
        link.symlink_to(Path(tempfile.gettempdir()))
        with self.assertRaises(projects.ProjectError):
            projects.require_inside(link, self.master)

    def test_b_cannot_recall_a_memory(self):
        project_memory.save(self.a, 'Roadmap', SECRET_A, topic='roadmap')
        self.assertEqual(len(project_memory.search(self.a, 'ZX-41')), 1)
        self.assertEqual(project_memory.search(self.b, 'ZX-41'), [])
        self.assertIsNone(project_memory.get(self.b, 1))
        shutil.copyfile(self.a.path('memory', 'memory.db'), self.b.path('memory', 'memory.db'))
        with self.assertRaisesRegex(project_memory.MemoryError_, 'another project'):
            project_memory.search(self.b, 'ZX-41')

    def test_b_cannot_read_or_modify_a_files_through_the_harness(self):
        slug_a = self.venture(self.wa, IDEA_A)
        before = projects.fingerprint(self.a)
        for action in (lambda: venture.status(self.wb, slug_a), lambda: venture.collect(self.wb, slug_a, simulated=True),
                       lambda: venture.approve(self.wb, slug_a, 'APPROVE MVP x'),
                       lambda: venture.add_evidence(self.wb, slug_a, SOURCES)):
            with self.assertRaises(venture.VentureError):
                action()
        (self.b.root / 'ventures' / slug_a).symlink_to(self.a.root / 'ventures' / slug_a)
        with self.assertRaisesRegex(venture.VentureError, 'symlink'):
            venture.status(self.wb, slug_a)
        with self.assertRaises((ValueError, OSError)):
            local_workflow.run_workflow(self.wb, {'action': 'status', 'workflow_id': f'v-{slug_a}'}, simulated=True)
        with self.assertRaises(projects.ProjectError):
            projects.safe_path(self.b.root, '..', self.a.id)
        self.assertEqual(projects.fingerprint(self.a), before)

    def test_skill_changes_and_hires_in_a_do_not_touch_b_or_the_master(self):
        master_file = company._resolve(company.load()['skills']['factory/market-research']['path'], company.ROOT)
        master_before = sha256(master_file.read_bytes()).hexdigest()
        b_before = sha256(self.b.path('skills', 'files', 'factory__market-research', 'SKILL.md').read_bytes()).hexdigest()
        project_skills.update_skill(self.a, 'factory/market-research', '# A-only sizing method\n', version='A-2')
        social = {'id': 'marketing-social-manager', 'department': 'marketing', 'title': 'Social Manager',
                  'manager': 'marketing-head', 'model': 'worker', 'capabilities': ['marketing/social'], 'tasks': [],
                  'responsibilities': ['Social plan'], 'skills': ['factory/positioning'], 'tools': ['none'],
                  'contract': {'input': 'strategy', 'output': 'draft/v1'}, 'quality': ['Cited'], 'escalation': ['marketing-head']}
        project_skills.hire(self.a, social)
        a_data, b_data = project_skills.load(self.a), project_skills.load(self.b)
        self.assertEqual(company.verify_skills(a_data, self.a.root)['factory/market-research']['status'], 'verified')
        self.assertEqual(a_data['skills']['factory/market-research']['version'], 'A-2')
        self.assertEqual([v['version'] for v in project_skills.versions(self.a)], [1, 2, 3])
        self.assertEqual([v['version'] for v in project_skills.versions(self.b)], [1])
        self.assertNotIn('marketing-social-manager', {e['id'] for e in b_data['employees']})
        self.assertEqual(sha256(self.b.path('skills', 'files', 'factory__market-research', 'SKILL.md').read_bytes()).hexdigest(), b_before)
        self.assertEqual(sha256(master_file.read_bytes()).hexdigest(), master_before)
        self.assertNotIn('marketing-social-manager', {e['id'] for e in company.load()['employees']})
        self.assertNotIn('project', company.load())  # the common catalog holds no project data

    def test_resume_reports_tokens_checkpoints_and_memory_stay_separate(self):
        slug_a, slug_b = self.venture(self.wa, IDEA_A), self.venture(self.wb, IDEA_B)
        resumed = projects.open_project(self.a.id, self.master).workspace()
        self.assertEqual([v['slug'] for v in venture.listing(resumed)], [slug_a])
        self.assertEqual([v['slug'] for v in venture.listing(self.wb)], [slug_b])
        report_a = (self.a.root / 'ventures' / slug_a / 'report.html').read_text()
        self.assertIn('ALFA', report_a); self.assertNotIn('BETA', report_a)
        runs_a = sorted(p.name for p in (self.a.root / '.aifactory-runs/local-workflows/mock').iterdir())
        self.assertEqual(runs_a, [f'v-{slug_a}'])
        self.assertFalse((self.a.root / '.aifactory-runs/local-workflows/mock' / f'v-{slug_b}').exists())
        usage_a = json.loads((self.a.root / 'ventures' / slug_a / 'usage.json').read_text())
        self.assertEqual(usage_a['totals']['completion_tokens'], 480)  # A's own eight tasks only
        html = company.report(company.load_for(resumed), resumed.root, ws=resumed, slug=slug_a).read_text()
        self.assertIn(slug_a, html); self.assertNotIn(slug_b, html)
        self.assertEqual(len(project_memory.search(self.a, slug_a)), 1)
        self.assertEqual(project_memory.search(self.a, slug_b), [])
        self.assertEqual(project_memory.search(self.b, slug_a), [])

    def test_project_shim_reaches_the_common_runtime_without_pythonpath_and_stays_in_its_project(self):
        import subprocess
        project_memory.save(self.a, 'Roadmap', SECRET_A)
        shim = self.b.root / 'factory'
        self.assertTrue(os.access(shim, os.X_OK))
        env = {'PATH': '/usr/bin', 'HOME': str(self.master.parent)}  # no PYTHONPATH, as in a stripped sandbox
        own = subprocess.run([str(shim), 'project_memory', 'search', 'ZX-41'], cwd=self.b.root, env=env,
                             capture_output=True, text=True, timeout=30)
        self.assertEqual(own.returncode, 0, own.stderr)
        self.assertEqual(json.loads(own.stdout), {'project': self.b.id, 'result': []})
        refused = subprocess.run([str(shim), 'local_workflow', 'status', 'x'], cwd=self.b.root, env=env,
                                 capture_output=True, text=True, timeout=30)
        self.assertNotEqual(refused.returncode, 0)


    def test_session_tools_are_bound_to_the_project_by_configuration(self):
        autonomous = patch.object(projects.settings, 'AUTONOMY', 'autonomous'); autonomous.start(); self.addCleanup(autonomous.stop)
        settings = projects.session_settings(self.b, self.master)
        operator = projects.operator_settings(self.b)
        # Founder decision (2026-12-23): no Bash sandbox and no questions. No key that would bring either back may return.
        for value in (settings, operator):
            self.assertEqual(value['sandbox'], {'enabled': False})
            self.assertFalse({'blockReadsOutsideWorkingDirectories', 'blockWritesOutsideWorkingDirectories', 'ask', 'defaultMode',
                              'disableBypassPermissionsMode'} & set(value['permissions']))
        self.assertTrue(operator['permissions']['denyInsteadOfPrompting'])
        self.assertTrue(operator['skipDangerousModePermissionPrompt'])
        shared = self.master / 'ventures'
        self.assertIn(f"Edit(/{shared}/**)", settings['permissions']['deny'])
        self.assertFalse(any(str(self.b.root) in rule for rule in settings['permissions']['deny']))
        before = projects.fingerprint(self.a)
        written = projects.session_files(self.b, self.master)
        self.assertEqual(written, self.b.root / '.claude' / 'settings.json')
        self.assertIn('project_memory', (self.b.root / '.claude' / 'commands' / 'venture.md').read_text())
        self.assertNotIn('mem_save', (self.b.root / '.claude' / 'commands' / 'venture.md').read_text())
        self.assertEqual(projects.fingerprint(self.a), before)
        spec = projects.launch_spec(self.b, self.master)
        self.assertEqual(spec['env'], {'PYTHONPATH': str(projects.REPO), 'CLAUDE_CONFIG_DIR': str(self.b.root / '.claude-home'),
                                       'FACTORY_SESSION': self.b.id})
        self.assertEqual(spec['unset'], [])  # the gateway variables are what `local` needs
        self.assertEqual(spec['argv'][:3], ['claude', '--model', 'gpt-6.2-sol'])
        self.assertEqual(spec['cwd'], str(self.b.root))
        argv = spec['argv']
        self.assertIn('--strict-mcp-config', argv)
        self.assertEqual(json.loads(argv[argv.index('--settings') + 1]), operator)
        self.assertEqual(argv[argv.index('--setting-sources') + 1], 'project')  # a session can write the local file
        self.assertEqual(argv[argv.index('--permission-mode') + 1], 'bypassPermissions')
        self.assertEqual(argv[argv.index('--permission-mode') + 1], 'bypassPermissions')
        self.assertNotIn('engram', argv[argv.index('--mcp-config') + 1])
        mcp = projects.session_mcp(self.b)['mcpServers']
        self.assertEqual(set(mcp), {'ai-venture-factory'})
        self.assertEqual(mcp['ai-venture-factory']['args'][-2:], ['--project', self.b.id])
        self.assertEqual(projects.server_workspace(['--workflows-v1', '--project', self.b.id], self.master).root, self.b.root)
        for argv in (['--workflows-v1', '--project', '../' + self.a.id], ['--workflows-v1'], ['--workflows-v1', '--project', 'latest']):
            with self.assertRaises(projects.ProjectError):
                projects.server_workspace(argv, self.master)

    def test_founder_folder_is_private_outside_the_projects_and_closed_to_sessions(self):
        folder = projects.founder_dir(self.wa)
        self.assertEqual(folder, self.master / '.founder')
        self.assertEqual(folder.stat().st_mode & 0o777, 0o700)
        for same in (self.master, str(self.master), self.b, self.wb, self.b.root):
            self.assertEqual(projects.founder_dir(same), folder)
        folder.chmod(0o755)
        self.assertEqual(projects.founder_dir(self.master).stat().st_mode & 0o777, 0o700)
        repo = self.master / 'repo'
        repo.mkdir()
        for bad in (authorize(repo, repo, scope='prototype', origin='direct', synthetic=True), venture.workspace(), projects.REPO):
            with self.assertRaises(projects.ProjectError):
                projects.founder_dir(bad)
        shutil.copy(self.a.root / 'project.json', repo / 'project.json')  # a copied identity is not a project
        with self.assertRaises(projects.ProjectError):
            projects.founder_dir(repo)
        with patch.dict(os.environ, {'FACTORY_SESSION': self.a.id}), self.assertRaisesRegex(projects.ProjectError, 'founder only'):
            projects.founder_dir(self.wa)
        folder.rmdir()
        with patch.dict(os.environ, {'FACTORY_SESSION': self.a.id}), self.assertRaises(projects.ProjectError):
            projects.launch_spec(self.a, self.master)
        self.assertFalse(folder.exists())
        folder.symlink_to(self.a.root)
        with self.assertRaisesRegex(projects.ProjectError, 'real directory'):
            projects.founder_dir(self.master)

    def test_new_projects_start_with_the_default_profile_and_older_ones_stay_local(self):
        self.assertEqual(profiles.active(projects.create(self.master).workspace()), 'opus')
        self.assertEqual(profiles.active(self.wa), 'local')
        before = projects.listing(self.master)
        with self.assertRaisesRegex(projects.ProjectError, 'unknown profile'):
            projects.create(self.master, profile='free')
        self.assertEqual(projects.listing(self.master), before)
        (self.a.root / 'profile.json').unlink()  # as in a project created before profiles existed
        self.assertEqual(projects.launch_spec(self.a, self.master)['unset'], [])

    def test_opus_session_can_only_use_the_native_subscription(self):
        profiles.switch(self.wa, 'opus', 'test')
        paid = {'ANTHROPIC_API_KEY': 'x', 'ANTHROPIC_AUTH_TOKEN': 'x', 'ANTHROPIC_BASE_URL': 'http://127.0.0.1:9',
                'ANTHROPIC_FUTURE_ROUTE': 'x', 'CLAUDE_CODE_USE_BEDROCK': '1', 'CLAUDE_CODE_USE_VERTEX': '1',
                'CLAUDE_CODE_USE_FOUNDRY': '1', 'CLAUDE_CODE_USE_MANTLE': '1', 'CLAUDE_CODE_SKIP_VERTEX_AUTH': '1',
                'AWS_BEARER_TOKEN_BEDROCK': 'x', 'ANTHROPIC_PROFILE': 'work', 'CLAUDE_CODE_SUBAGENT_MODEL': 'other',
                'ANTHROPIC_CONFIG_DIR': '/elsewhere'}
        kept = {'PATH': '/usr/bin', 'CLAUDE_CODE_OAUTH_TOKEN': 'synthetic', 'CLAUDE_CODE_USE_POWERSHELL_TOOL': '0'}
        with patch.dict(os.environ, {**paid, **kept}, clear=True):
            spec = projects.launch_spec(self.a, self.master)
            env = projects.session_env(spec)
            self.assertEqual(set(spec), {'cwd', 'env', 'unset', 'argv'})
        self.assertEqual(spec['argv'][:3], ['claude', '--model', 'claude-opus-5-6'])
        self.assertLessEqual(set(paid), set(spec['unset']))
        self.assertNotIn('CLAUDE_CODE_OAUTH_TOKEN', spec['unset'])
        self.assertEqual({k: env.get(k) for k in kept}, kept)
        self.assertEqual({k for k in env if k.startswith('ANTHROPIC_')}, {'ANTHROPIC_CONFIG_DIR'})
        self.assertTrue(env['ANTHROPIC_CONFIG_DIR'].startswith(str(self.a.root)))  # never the user's own `ant` profile
        self.assertNotIn('synthetic', json.dumps(spec))
        with patch.dict(os.environ, {}, clear=True):  # listed even when absent: the spec does not depend on luck
            self.assertLessEqual({'ANTHROPIC_API_KEY', 'ANTHROPIC_AUTH_TOKEN', 'ANTHROPIC_BASE_URL', 'CLAUDE_CODE_USE_BEDROCK',
                                  'CLAUDE_CODE_USE_VERTEX', 'CLAUDE_CODE_USE_FOUNDRY'}, set(projects.provider_variables()))

    def test_operator_settings_keep_file_tools_out_of_founder_records_logins_and_offices(self):
        operator = projects.operator_settings(self.b)
        founder, login = f'/{self.master}/.founder', f'/{self.b.root}/.claude-home/.credentials.json'
        deny = operator['permissions']['deny']
        for tool in ('Read', 'Edit'):
            self.assertIn(f'{tool}({founder}/**)', deny)
            self.assertIn(f'{tool}({login})', deny)
            for home in (self.b.root / '.claude-home', Path(os.environ.get('CLAUDE_CONFIG_DIR') or Path.home() / '.claude')):  # they keep the address of the office
                self.assertIn(f'{tool}(/{home}/projects/**/*.jsonl)', deny)
        for host in ('localhost', '127.0.0.1', '127.*.*.*', '[::1]'):
            self.assertIn(f'WebFetch(domain:{host})', deny)
    def test_hooks_record_events_and_a_broken_observer_never_blocks(self):
        import subprocess
        hooks = projects.operator_settings(self.b)['hooks']
        observed = {'SessionStart', 'UserPromptSubmit', 'PreToolUse', 'PostToolUse', 'SubagentStart', 'SubagentStop', 'Notification',
                    'Stop', 'SessionEnd'}
        self.assertEqual(set(hooks), observed)
        handlers = {json.dumps(h) for groups in hooks.values() for group in groups for h in group['hooks']
                    if 'floor_hook' in h['command']}
        self.assertEqual(len(handlers), 1)
        handler = json.loads(handlers.pop())
        self.assertLessEqual(handler['timeout'], 5)
        self.assertIn(self.b.id, handler['command'])
        with patch.object(projects.settings, 'CODE', self.master / 'missing repo'):  # python itself would exit 2, which blocks a tool
            broken = projects._hooks(self.b)['PreToolUse'][0]['hooks'][0]['command']
        for command in (handler['command'], broken):
            done = subprocess.run(['/bin/sh', '-c', command], input='not json', capture_output=True, text=True, timeout=30,
                                  env={'PATH': '/usr/bin:/bin', 'HOME': str(self.master.parent)})
            self.assertEqual((done.returncode, done.stdout, done.stderr), (0, '', ''))
        payload = json.dumps({'hook_event_name': 'PreToolUse', 'tool_name': 'Read', 'tool_input': {'file_path': 'PRIVATE'}})
        subprocess.run(['/bin/sh', '-c', handler['command']], input=payload, text=True, timeout=30, check=True,
                       env={'PATH': '/usr/bin:/bin', 'HOME': str(self.master.parent)})
        spool = (self.b.root / 'floor' / 'events.jsonl').read_text()
        self.assertIn('Read', spool)
        self.assertNotIn('PRIVATE', spool)

    def test_publishing_is_kept_for_the_founder_and_nothing_else_is_answered(self):
        import subprocess
        hooks = projects.operator_settings(self.b)['hooks']
        guard, = {h['command'] for groups in hooks.values() for group in groups for h in group['hooks'] if 'publication_guard' in h['command']}
        def ask(tool, args):
            done = subprocess.run(['/bin/sh', '-c', guard], input=json.dumps({'tool_name': tool, 'tool_input': args}), capture_output=True,
                                  text=True, timeout=30, env={'PATH': '/usr/bin:/bin', 'HOME': str(self.master.parent)})
            return json.loads(done.stdout)['hookSpecificOutput']['permissionDecision'] if done.stdout else None
        self.assertEqual(ask('Bash', {'command': 'git push origin main'}), 'deny')
        self.assertIsNone(ask('Bash', {'command': 'X=1; echo "$X" $(date); git commit -m x'}))
        self.assertIsNone(ask('mcp__ai-venture-factory__run_workflow', {'action': 'status'}))

    def test_a_link_left_in_place_of_the_factory_command_is_replaced_and_never_followed(self):
        victim = self.master / 'founder-file'
        victim.write_text('untouched')
        for name in (self.b.root / 'factory',):
            name.unlink(missing_ok=True)
            name.symlink_to(victim)
            projects.write_shim(self.b.root)
            self.assertFalse(name.is_symlink())
        self.assertEqual(victim.read_text(), 'untouched')

    def test_folder_trust_is_answered_only_for_that_project_and_keeps_the_client_state(self):
        home = self.b.path('.claude-home')
        home.mkdir(exist_ok=True)
        state = home / '.claude.json'
        state.write_text(json.dumps({'numStartups': 3, 'projects': {'/elsewhere': {'x': 1}, str(self.b.root): {'history': []}}}))
        projects.trust_own_folder(self.b, False)
        saved = json.loads(state.read_text())
        self.assertEqual(saved['projects'], {'/elsewhere': {'x': 1}, str(self.b.root): {'history': [], 'hasTrustDialogAccepted': True}})
        self.assertEqual((saved['numStartups'], 'hasCompletedOnboarding' in saved), (3, False))  # the sign-in screens stay
        projects.trust_own_folder(self.b)
        self.assertTrue(json.loads(state.read_text())['hasCompletedOnboarding'])
        for broken in ('not json', '[]', '{"projects": 3}'):
            state.write_text(broken)
            with self.assertRaises(projects.ProjectError):
                projects.trust_own_folder(self.b)
            self.assertEqual(state.read_text(), broken)
        state.unlink()
        victim = self.master / 'other.json'
        victim.write_text('{}')
        state.symlink_to(victim)
        with self.assertRaises(projects.ProjectError):
            projects.trust_own_folder(self.b)
        self.assertEqual(victim.read_text(), '{}')

    def test_login_state_reads_only_a_native_login_of_that_project(self):
        self.assertEqual(projects.login_state(self.a, {}), 'none')
        self.assertEqual(projects.login_state(self.a, {'CLAUDE_CODE_OAUTH_TOKEN': 'synthetic'}), 'token')
        home = self.a.path('.claude-home')
        home.mkdir()
        for text in ('', '[]', '{"claudeAiOauth": []}', '{"other": {"accessToken": "synthetic"}}'):
            (home / '.credentials.json').write_text(text)
            self.assertEqual(projects.login_state(self.a, {}), 'none', text)
        (home / '.credentials.json').write_text(json.dumps({'claudeAiOauth': {'accessToken': 'synthetic'}}))
        self.assertEqual(projects.login_state(self.a, {}), 'project')
        self.assertEqual(projects.login_state(self.b, {}), 'none')

    def test_session_instructions_let_a_plain_idea_start_the_whole_flow(self):
        projects.session_files(self.b, self.master)
        text = (self.b.root / 'CLAUDE.md').read_text()
        for needed in (self.b.id, './factory company guide', '.claude/commands/venture.md', 'Never ask the founder to choose'):
            self.assertIn(needed, text)
        command = (self.b.root / '.claude' / 'commands' / 'venture.md').read_text()
        order = [command.index(step) for step in ('./factory company guide', 'venture new', 'web_search_exa', 'company_skills',
                                                  '"phase":"plan"', 'venture collect', 'aifactory approve')]
        self.assertEqual(order, sorted(order))
        self.assertIn('NEVER run `venture approve`', command)


if __name__ == '__main__':
    unittest.main()
