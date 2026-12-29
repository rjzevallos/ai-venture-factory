"""The native Director boundary; no Codex account or employee transport is used here."""

import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from aifactory import profiles, projects


class CodexDirectorTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.master = self.root / 'factory'
        self.master.mkdir()
        self.home = self.root / 'personal-codex'
        self.home.mkdir(mode=0o700)
        self.executable = self.root / 'codex'
        self.isolator = self.root / 'isolated-runner'
        for path in (self.executable, self.isolator):
            path.write_text('#!/bin/sh\nexit 95\n')
            path.chmod(0o700)
        self.install = {'AIFACTORY_CODEX_HOME': str(self.home), 'AIFACTORY_CODEX_BIN': str(self.executable),
                        'AIFACTORY_CODEX_RUNNER': str(self.isolator), 'AIFACTORY_HOME': str(self.master),
                        'AIFACTORY_CONFIG': str(self.root / 'missing.toml'), 'PATH': '/usr/bin:/bin'}

    def _create(self):
        return projects.create(self.master, label='Synthetic Factory', profile='codex')

    def test_native_profile_is_opt_in_and_does_not_change_existing_workers(self):
        catalog = profiles._catalogue()
        self.assertIn(catalog['default'], {'opus', 'local'})
        self.assertEqual(catalog['profiles']['codex']['director']['provider'], 'codex-cli')
        self.assertEqual(catalog['profiles']['codex']['worker'], catalog['profiles']['local']['worker'])
        self.assertNotIn('fallback', catalog['profiles']['codex'])
        self.assertEqual(catalog['profiles']['opus']['director']['provider'], 'claude-subscription')

    def test_codex_launch_uses_only_the_dedicated_installation_and_bound_mcp(self):
        with patch.dict(os.environ, self.install | {'ANTHROPIC_API_KEY': 'fixture', 'OPENAI_API_KEY': 'fixture',
                                                    'GITHUB_TOKEN': 'fixture', 'CODEX_HOME': '/ambient'}, clear=True):
            project = self._create()
            with patch.object(projects, 'session_mcp', side_effect=AssertionError('Claude MCP configuration accessed')):
                spec = projects.launch_spec(project, shared_login=True, extra=('A synthetic idea',))
            env = projects.session_env(spec)
        self.assertEqual(spec['cwd'], str(project.root))
        self.assertEqual(spec['argv'][:2], [str(self.isolator), str(self.executable)])
        self.assertEqual(spec['argv'][-2:], ['--', 'A synthetic idea'])
        self.assertIn('read-only', spec['argv'])
        self.assertIn('shell_tool', spec['argv'])
        self.assertEqual(sum('Ponytail (full)' in arg for arg in spec['argv']), 1)
        self.assertEqual(env['CODEX_HOME'], str(self.home))
        self.assertEqual(env['FACTORY_SESSION'], project.id)
        self.assertTrue({'OPENAI_API_KEY', 'ANTHROPIC_API_KEY', 'GITHUB_TOKEN'}.isdisjoint(env))
        self.assertFalse((project.root / '.claude-home').exists())
        self.assertIn('factory_quality', (project.root / 'AGENTS.md').read_text())

    def test_no_dedicated_session_and_no_isolator_fail_closed_before_preparing_launch(self):
        with patch.dict(os.environ, self.install, clear=True):
            project = self._create()
            for key in ('AIFACTORY_CODEX_HOME', 'AIFACTORY_CODEX_RUNNER'):
                with self.subTest(key=key), patch.dict(os.environ, {key: ''}):
                    with self.assertRaisesRegex(projects.ProjectError, key):
                        projects.launch_spec(project)
                    self.assertFalse((project.root / 'AGENTS.md').exists())

    def test_operator_can_prepare_a_codex_project_without_either_client_or_credentials(self):
        env = {'AIFACTORY_HOME': str(self.master), 'AIFACTORY_CONFIG': self.install['AIFACTORY_CONFIG'],
               'PATH': '/usr/bin:/bin', 'HOME': str(self.root)}
        process = subprocess.run(projects.settings.start('cli', 'new', '--profile', 'codex', '--no-start', 'Synthetic idea'),
                                 env=env, text=True, capture_output=True, timeout=20)
        self.assertEqual(process.returncode, 0, process.stderr)
        root = Path(json.loads(process.stdout)['path'])
        self.assertTrue((root / 'AGENTS.md').is_file())
        self.assertFalse((root / '.claude-home').exists())

    def test_swift_resolution_refuses_a_founder_switch_to_claude_in_an_open_codex_session(self):
        with patch.dict(os.environ, self.install, clear=True):
            project = self._create()
            self.assertIsInstance(profiles.worker(project.workspace()), profiles.StrataWorker)
            profiles.switch(project.workspace(), 'opus', 'Founder paused the Codex session')
            with patch.dict(os.environ, {'FACTORY_CODEX_DIRECTOR': project.id}):
                with self.assertRaisesRegex(profiles.ProfileError, 'Codex Director'):
                    profiles.worker(project.workspace())

    def test_rejected_runner_does_not_mark_a_codex_idea_delivered(self):
        self.isolator.write_text('#!/bin/sh\nexit 95\n')
        process = subprocess.run(projects.settings.start('cli', 'new', '--profile', 'codex', 'Synthetic idea'),
                                 env=self.install, text=True, capture_output=True, timeout=20)
        self.assertEqual(process.returncode, 95, process.stderr)
        metadata, = self.master.glob('projects/*/project.json')
        row = json.loads(metadata.read_text())
        self.assertEqual(row['idea'], 'Synthetic idea')
        self.assertNotIn('started', row)

    def test_real_stdio_server_exposes_quality_without_founder_actions(self):
        with patch.dict(os.environ, self.install, clear=True):
            project = self._create()
        env = self.install | {'FACTORY_SESSION': project.id}
        requests = [
            {'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2025-03-26'}},
            {'method': 'notifications/initialized'},
            {'id': 2, 'method': 'tools/list'},
            {'id': 3, 'method': 'tools/call', 'params': {'name': 'factory_quality', 'arguments': {}}},
            {'id': 4, 'method': 'tools/call', 'params': {'name': 'factory_quality', 'arguments': {'project': 'another'}}},
            {'id': 5, 'method': 'tools/call', 'params': {'name': 'approve', 'arguments': {}}},
            {'id': 6, 'method': 'tools/call', 'params': {'name': 'run_workflow', 'arguments':
                {'action': 'venture', 'slug': 'proposal', 'phase': 'build'}}},
        ]
        process = subprocess.run(projects.settings.start('mcp_server', '--project', project.id, '--director', 'codex'),
                                 input=''.join(json.dumps({'jsonrpc': '2.0', **r}) + '\n' for r in requests),
                                 text=True, capture_output=True, env=env, cwd=project.root, timeout=20)
        self.assertEqual(process.returncode, 0, process.stderr)
        responses = {r['id']: r for r in map(json.loads, process.stdout.splitlines())}
        self.assertEqual({t['name'] for t in responses[2]['result']['tools']},
                         {'run_workflow', 'company_hr', 'company_skills', 'factory_quality'})
        status = json.loads(responses[3]['result']['content'][0]['text'])
        self.assertEqual(status, {'status': 'not-measured', 'ventures': []})
        self.assertEqual(responses[4]['error']['code'], -32602)
        self.assertEqual(responses[5]['error']['code'], -32602)
        self.assertIn('founder', responses[6]['error']['message'])
        workflow, = (t for t in responses[2]['result']['tools'] if t['name'] == 'run_workflow')
        self.assertEqual(workflow['inputSchema']['properties']['phase']['enum'], ['plan'])
        event_file = project.root / 'floor' / 'events.jsonl'
        self.assertIn('Checking quality', event_file.read_text())
        self.assertNotIn('another', event_file.read_text())


if __name__ == '__main__':
    unittest.main()
