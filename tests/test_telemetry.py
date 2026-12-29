import json
from pathlib import Path
import tempfile
import unittest

try:
    from aifactory import telemetry
except (ImportError, ModuleNotFoundError) as exc:
    if getattr(exc, 'name', None) != 'aifactory':
        raise
    telemetry = None


BASE = {
    'task_id': 'T1', 'role': 'implementation', 'provider': 'opencode',
    'model': 'sandbox/example', 'complexity': 'small', 'risk': 'low',
    'started_at': '2026-12-02T00:00:00Z', 'ended_at': '2026-12-02T00:00:01Z',
    'status': 'validated', 'validation': 'passed', 'evidence': 'measured',
}


class TelemetryTest(unittest.TestCase):
    def setUp(self):
        self.assertIsNotNone(telemetry, 'Public telemetry API is missing')

    def test_round_trip_has_only_structured_metadata(self):
        event = telemetry.ExecutionEvent(**BASE, files_changed=('src/module.py',), tokens=0)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'events.jsonl'
            telemetry.append_event(path, event)
            row = json.loads(path.read_text(encoding='utf-8'))
            self.assertEqual(row['task_id'], 'T1')
            self.assertEqual(row['files_changed'], ['src/module.py'])
            self.assertEqual(row['tokens'], 0)
            self.assertIsNone(row['cost_eur'])
            self.assertEqual(list(telemetry.read_events(path)), [event])

    def test_secret_prompt_and_unsafe_paths_are_not_persisted(self):
        with self.assertRaises(TypeError):
            telemetry.ExecutionEvent(**BASE, prompt='private content')
        for overrides in (
            {'task_id': 'sk-test123456789'}, {'model': 'ghp_abcdefghijklmnopqrstuvwxyz'},
            {'status': 'stdout with a raw prompt'}, {'files_changed': ('../neighbor.py',)},
            {'files_changed': ('nested/.env.production',)}, {'files_changed': ('/private/key',)},
            {'files_changed': ('C:\\private.txt',)}, {'files_changed': ('credentials.json',)},
            {'files_changed': ('app//routes.py',)}, {'esc_reason': 'authorization=xyz'},
        ):
            with self.subTest(field=overrides):
                with self.assertRaises(ValueError) as raised:
                    telemetry.ExecutionEvent(**(BASE | overrides))
                self.assertNotIn(', '.join(map(str, overrides.values())), str(raised.exception))

    def test_invalid_runtime_metadata_is_rejected(self):
        for overrides in (
            {'tokens': -1}, {'tokens': True}, {'cost_eur': float('nan')},
            {'retry_count': -1}, {'started_at': '2026-12-02'},
            {'ended_at': '2026-12-01T10:00:00Z'}, {'evidence': 'unknown', 'tokens': 2},
        ):
            with self.subTest(field=overrides), self.assertRaises(ValueError):
                telemetry.ExecutionEvent(**(BASE | overrides))

    def test_aggregation_distinguishes_simulations_unique_tasks_and_measured_tokens(self):
        rows = [
            telemetry.ExecutionEvent(**BASE, tokens=17, cost_eur=0),
            telemetry.ExecutionEvent(**(BASE | {'evidence': 'measured'}), tokens=5, retry_count=1),
            telemetry.ExecutionEvent(**(BASE | {'task_id': 'T2', 'evidence': 'simulated'}), tokens=980),
            telemetry.ExecutionEvent(**(BASE | {'task_id': 'T1', 'provider': 'codex', 'model': 'session'})),
            telemetry.ExecutionEvent(**(BASE | {'task_id': 'T3', 'provider': 'local', 'model': 'none'})),
            telemetry.ExecutionEvent(**(BASE | {'task_id': 'T3', 'provider': 'opencode', 'evidence': 'unknown', 'status': 'blocked'})),
        ]
        grouped = {row['provider']: row for row in telemetry.summarize_usage(rows)}
        self.assertEqual(grouped['opencode']['measured_tasks'], 1)
        self.assertEqual(grouped['opencode']['simulated_tasks'], 1)
        self.assertEqual(grouped['opencode']['unknown_tasks'], 1)
        self.assertEqual(grouped['opencode']['measured_tokens'], 22)
        self.assertEqual(grouped['codex']['measured_tasks'], 1)
        self.assertIsNone(grouped['codex']['measured_tokens'])
        self.assertEqual(grouped['local']['measured_tasks'], 1)

    def test_failure_rate_and_latency_use_only_measured_finished_attempts(self):
        rows = [telemetry.ExecutionEvent(**BASE),
                telemetry.ExecutionEvent(**(BASE | {'status':'failed','validation':'failed','ended_at':'2026-12-02T00:00:03Z'})),
                telemetry.ExecutionEvent(**(BASE | {'status':'failed','validation':'failed','evidence':'simulated','ended_at':'2026-12-02T00:01:00Z'}))]
        summary = telemetry.summarize_usage(rows)[0]
        self.assertEqual((summary['measured_failed_attempts'], summary['measured_failure_rate'], summary['mean_latency_ms']), (1, 0.5, 2000))
        simulated = telemetry.summarize_usage(rows[2:])[0]
        self.assertIsNone(simulated['measured_failure_rate'])
        self.assertIsNone(simulated['mean_latency_ms'])

    def test_log_cannot_follow_a_symlink(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            original = folder / 'other.txt'
            original.write_text('leave unchanged', encoding='utf-8')
            alias = folder / 'events.jsonl'
            alias.symlink_to(original)
            with self.assertRaises((ValueError, OSError)):
                telemetry.append_event(alias, telemetry.ExecutionEvent(**BASE))
            self.assertEqual(original.read_text(encoding='utf-8'), 'leave unchanged')

    def test_invalid_ndjson_errors_do_not_echo_the_row(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'events.jsonl'
            path.write_text('{"prompt":"never echo this raw input"}\n', encoding='utf-8')
            with self.assertRaises(ValueError) as raised:
                list(telemetry.read_events(path))
            self.assertNotIn('never echo', str(raised.exception))
