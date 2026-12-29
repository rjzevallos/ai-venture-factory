"""Exercise the fixed probe contract without starting Bubblewrap."""

import importlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from aifactory.adapters.transport import ProcessResult


class IsolationProbeTests(unittest.TestCase):
    def setUp(self):
        try:
            self.isolation = importlib.import_module('aifactory.broker.isolation')
        except ModuleNotFoundError as error:
            if error.name not in {'aifactory.broker', 'aifactory.broker.isolation'}:
                raise
            self.fail('Offline isolation probe has not been implemented')

    @staticmethod
    def observation():
        return {
            'schema': 'harness-isolation-probe/v1',
            'namespaces': {'mnt': 'mnt:[201]', 'pid': 'pid:[202]', 'net': 'net:[203]', 'user': 'user:[204]'},
            'checks': {'runtime_read_only': True, 'private_tmp': True, 'restricted_mounts': True,
                       'no_host_paths': True, 'minimal_environment': True, 'loopback_only': True,
                       'privileges_dropped': True},
            'environment': {'unexpected': [], 'missing': [], 'mismatched': []},
        }

    def test_fixed_plan_has_no_network_or_host_mount_injection(self):
        plan = self.isolation.probe_plan()
        self.assertEqual(plan[0], '/usr/bin/bwrap')
        for flag in ('--unshare-all', '--unshare-user', '--disable-userns', '--die-with-parent', '--new-session', '--clearenv'):
            self.assertIn(flag, plan)
        self.assertEqual(plan[plan.index('--cap-drop') + 1], 'ALL')
        self.assertEqual(plan[plan.index('--proc') + 1], '/proc')
        # /usr is a read-only tmpfs holding only the runtime subtrees: a recursive /usr bind would
        # expose WSL host submounts (/usr/lib/wsl/drivers over 9p, kernel module overlays).
        self.assertEqual([plan[i + 1] for i, word in enumerate(plan) if word == '--tmpfs'], ['/usr', '/tmp'])
        self.assertEqual(plan[plan.index('--remount-ro') + 1], '/usr')
        self.assertEqual([(plan[i + 1], plan[i + 2]) for i, word in enumerate(plan) if word == '--ro-bind'],
                         [(path, path) for path in self.isolation.RUNTIME_BINDS])
        self.assertTrue(all(not path.startswith(('/usr/lib/wsl', '/usr/lib/modules', '/usr/src'))
                            for path in self.isolation.RUNTIME_BINDS))
        for flag in ('--share-net', '--bind', '--dev-bind', '--perms', '--ro-bind-try', '--setenv-fd'):
            self.assertNotIn(flag, plan)
        self.assertEqual(plan[plan.index('--') + 1:-1], ('/usr/bin/python3', '-I', '-S', '-B', '-c'))
        compile(plan[-1], '<fixed-isolation-probe>', 'exec')

    def test_distinct_namespaces_and_all_checks_report_only_observation(self):
        with (
            patch.object(self.isolation, '_host_namespaces', return_value={'mnt': 'mnt:[101]', 'pid': 'pid:[102]', 'net': 'net:[103]', 'user': 'user:[104]'}),
            patch.object(self.isolation, 'capture_local', return_value=ProcessResult(0, json.dumps(self.observation()))) as capture,
        ):
            result = self.isolation.run_probe(timeout=7)
        capture.assert_called_once_with(self.isolation.probe_plan(), Path('/'), timeout=7, output_limit=4096)
        self.assertEqual((result.status, result.reason), ('observed', 'offline-probe-passed'))
        self.assertIn('namespace_separation', result.checks)
        self.assertNotIn('201', repr(result))

    def test_host_or_bad_namespace_proof_fails_closed(self):
        host = {'mnt': 'mnt:[101]', 'pid': 'pid:[102]', 'net': 'net:[103]', 'user': 'user:[104]'}
        for bad in (host['net'], 'net:[0]', 'mnt:[203]', 203):
            sample = self.observation()
            sample['namespaces']['net'] = bad
            with self.subTest(bad=bad), patch.object(self.isolation, '_host_namespaces', return_value=host), patch.object(
                self.isolation, 'capture_local', return_value=ProcessResult(0, json.dumps(sample)),
            ):
                result = self.isolation.run_probe()
                self.assertEqual(result.status, 'blocked')
                self.assertEqual(result.checks, ())

    def test_malformed_or_false_checks_cannot_pass_even_on_zero_exit(self):
        raw_false = self.observation()
        raw_false['checks']['runtime_read_only'] = False
        raw_int = self.observation()
        raw_int['checks']['private_tmp'] = 1
        raw_unknown = self.observation()
        raw_unknown['checks']['extra'] = True
        for raw in ('not JSON', '{}', json.dumps(raw_false), json.dumps(raw_int), json.dumps(raw_unknown),
                    json.dumps(self.observation()).replace('"private_tmp": true', '"private_tmp": false, "private_tmp": true'),
                    ' ' * 4097):
            with self.subTest(raw=raw[:90]), patch.object(self.isolation, 'capture_local', return_value=ProcessResult(0, raw)):
                self.assertEqual(self.isolation.run_probe().status, 'blocked')

    def test_launch_failures_do_not_disclose_raw_output_or_claim_checks(self):
        for process, reason in ((ProcessResult(None, 'raw-host-path', failure='timeout'), 'probe-timeout'),
                                (ProcessResult(1, 'raw-host-path'), 'sandbox-execution-failed'),
                                (ProcessResult(None, 'raw-host-path', failure='provider-unavailable'), 'launcher-unavailable')):
            with self.subTest(reason=reason), patch.object(self.isolation, 'capture_local', return_value=process):
                result = self.isolation.run_probe()
                self.assertEqual((result.status, result.reason, result.checks), ('blocked', reason, ()))
                self.assertNotIn('raw-host-path', repr(result))

    def test_invalid_budget_and_unverifiable_parent_do_not_launch(self):
        with patch.object(self.isolation, 'capture_local') as capture:
            for timeout in (0, 31, float('nan'), True, '5'):
                with self.subTest(timeout=timeout), self.assertRaises(ValueError):
                    self.isolation.run_probe(timeout=timeout)
            with patch.object(self.isolation, '_host_namespaces', side_effect=OSError('raw-host-path')):
                self.assertEqual(self.isolation.run_probe().reason, 'parent-namespaces-unverified')
            capture.assert_not_called()
