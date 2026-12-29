"""Offline preflight is portable; it must not treat a probe as platform acceptance."""

from contextlib import redirect_stdout
from io import StringIO
import json
import platform
import unittest
from unittest.mock import patch

from aifactory import cli


class PortableDoctorTests(unittest.TestCase):
    def test_native_platform_is_reported_without_provider_checks(self):
        output = StringIO()
        with patch.object(cli, 'checks', side_effect=AssertionError('online doctor path used')), redirect_stdout(output):
            result = cli.main(['doctor', '--offline', '--json'])
        report = json.loads(output.getvalue())
        self.assertEqual(report['system'], platform.system())
        self.assertEqual(report['authentication'], 'not-checked')
        self.assertFalse(report['optional_tools']['strata_required'])
        self.assertFalse(report['optional_tools']['gpu_required'])
        self.assertEqual(result, 0 if platform.system() == 'Linux' else 1)

    def test_unqualified_native_platforms_never_enable_generated_execution(self):
        for system in ('Darwin', 'Windows'):
            with self.subTest(system=system), patch.object(cli.platform, 'system', return_value=system), redirect_stdout(StringIO()) as output:
                self.assertEqual(cli.main(['doctor', '--offline', '--json']), 1)
                report = json.loads(output.getvalue())
                self.assertEqual(report['core']['state'], 'unsupported')
                self.assertEqual(report['isolation']['state'], 'blocked')
                self.assertIn('generated_work', report['isolation'])
                self.assertEqual(report['isolation']['generated_work'], 'blocked')
