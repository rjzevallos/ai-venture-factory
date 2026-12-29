"""Real Bubblewrap isolation: the probe's seven checks plus six positive/negative checks.

Acceptance (normal shell; strict, never passes on skips or a blocked probe):
    python3 -B -m tests.test_isolation_live
In the ordinary development suite (e.g. inside the agent sandbox, which forbids nested user
namespaces) the class is skipped unless FACTORY_ISOLATION_ACCEPTANCE=1.
Only fixed hand-written scripts are executed.
"""
import os
from pathlib import Path
import sys
import tempfile
import unittest

from aifactory.broker import isolation, sandbox_run

STRICT = __name__ == '__main__' or os.environ.get('FACTORY_ISOLATION_ACCEPTANCE') == '1'
PROBE = isolation.run_probe()
EXPECTED_TESTS = 7


@unittest.skipUnless(STRICT or PROBE.status == 'observed', f'isolation probe not passing here: {PROBE}')
class LiveIsolationTests(unittest.TestCase):
    def test_probe_passes_all_seven_checks(self):
        self.assertEqual(PROBE.status, 'observed', f'blocked: {PROBE.reason} {PROBE.checks} {PROBE.environment}')
        self.assertEqual(set(PROBE.checks), {'namespace_separation', *isolation._CHECKS})

    def run_script(self, body, timeout=20):
        with tempfile.TemporaryDirectory() as app:
            Path(app, 'check.py').write_text(body)
            return sandbox_run.run(app, 'check.py', timeout=timeout)

    def test_positive_stdlib_python_runs_and_reads_app(self):
        out = self.run_script('import json, sqlite3, http.server\nprint(open("/app/check.py").read()[:6])')
        self.assertEqual((out['status'], out['exit_code']), ('completed', 0), out)
        self.assertEqual(out['stdout'].strip(), 'import')

    def test_negative_app_is_read_only(self):
        out = self.run_script('open("/app/x", "w").write("x")')
        self.assertNotEqual(out['exit_code'], 0)
        self.assertIn('Read-only file system', out['stderr'])

    def test_negative_no_host_paths_or_wsl_submounts(self):
        out = self.run_script('import os\nprint([p for p in ("/home", "/root", "/mnt", "/etc/passwd", "/usr/lib/wsl", '
                              '"/usr/lib/modules", "/usr/src", "/run") if os.path.exists(p)])')
        self.assertEqual(out['stdout'].strip(), '[]', out)

    def test_negative_no_network_beyond_loopback(self):
        out = self.run_script('import socket\ns = socket.socket()\ns.settimeout(2)\n'
                              'try:\n    s.connect(("1.1.1.1", 443))\n    print("connected")\n'
                              'except OSError as e:\n    print("blocked", e.errno)')
        self.assertTrue(out['stdout'].startswith('blocked'), out)

    def test_negative_environment_and_privileges_are_minimal(self):
        out = self.run_script('import json, os\nprint(json.dumps({"names": sorted(os.environ), "pwd_is_cwd": '
                              'os.environ.get("PWD", os.getcwd()) == os.getcwd() == "/app"}))\n'
                              'print([l for l in open("/proc/self/status") if l.startswith(("CapEff", "NoNewPrivs"))])')
        env = __import__('json').loads(out['stdout'].splitlines()[0])
        self.assertTrue({'HOME', 'LC_ALL', 'PATH'} <= set(env['names']) <= {'HOME', 'LC_ALL', 'PATH', 'PWD'}, env)
        self.assertTrue(env['pwd_is_cwd'], env)  # bwrap keeps PWD only as the sandbox working directory
        self.assertIn('CapEff:\\t0000000000000000', out['stdout'])

    def test_negative_timeout_is_enforced(self):
        # A CPU-bound loop also reaches RLIMIT_CPU and can be killed before the wall timer fires.
        out = self.run_script('import time\ntime.sleep(10)\nprint("too late")', timeout=2)
        self.assertEqual((out['status'], out['exit_code'], out['stdout']), ('timeout', None, ''))


def acceptance():
    """Exit 0 only if every live test ran and passed: skips or a blocked probe fail the acceptance."""
    result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(LiveIsolationTests))
    ok = result.wasSuccessful() and not result.skipped and result.testsRun == EXPECTED_TESTS
    print(f'isolation acceptance: {"PASS" if ok else "FAIL"} (ran {result.testsRun}/{EXPECTED_TESTS}, '
          f'skipped {len(result.skipped)}, probe {PROBE.status}/{PROBE.reason})')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(acceptance())
