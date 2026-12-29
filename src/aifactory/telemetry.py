"""Bounded local execution metadata; never accept prompts or provider output."""

from collections import defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import asdict, dataclass
from datetime import datetime
import json
import os
from pathlib import Path
import re
import stat


EVIDENCE = frozenset({'measured', 'simulated', 'unknown'})
_STATUSES = frozenset({
    'attempted', 'blocked', 'failed', 'invalid', 'not_run', 'paused', 'proposed',
    'ready', 'rejected', 'skipped', 'succeeded', 'validated',
})
_VALIDATIONS = frozenset({'blocked', 'failed', 'not_run', 'passed', 'unknown'})
_REASONS = frozenset({
    'authorization_required', 'budget_unverified', 'capability_missing', 'confidential',
    'critical_reasoning', 'failed_tests', 'filesystem_denied', 'invalid_output',
    'isolation_unavailable', 'missing_capability', 'model_unavailable', 'not_authorized',
    'provider_unavailable', 'quota_exhausted', 'rate_limit', 'secret_detected',
    'timeout', 'unauthorized_filesystem_access', 'unexpected_cost', 'unexpected_provider_cost',
    'unsafe_delegation', 'workspace_denied', 'provider_cooldown', 'provider_cooldown_unknown',
    'quota_state_unverified', 'quota_probe_in_progress', 'local_unavailable', 'local_model_unavailable',
})
_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:+-]{0,127}\Z')
_PART = re.compile(r'[A-Za-z0-9_.+@-]{1,128}\Z')
_SECRET = re.compile(
    r'(?:^|[/._-])(?:sk[-_]|gh[pousr]_|github_pat_|xox[baprs]-|akia[0-9a-z]{12}|'
    r'asia[0-9a-z]{12}|(?:api[_-]?keys?|access[_-]?tokens?|secret[s]?|credential[s]?|'
    r'passwords?|identity|auth)(?:[._/-]|$))', re.IGNORECASE,
)
_PRIVATE_FILE = re.compile(r'^(?:\.env(?:$|[.-])|\.git(?:$)|\.ssh(?:$)|id_(?:rsa|ed25519)|\.npmrc$|\.netrc$)', re.IGNORECASE)
_MAX_EVENT_BYTES = 16_384


def _timestamp(value: str) -> datetime:
    if not isinstance(value, str) or not re.fullmatch(
        r'\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{1,6})?(?:Z|[+-]\d{2}:\d{2})', value
    ):
        raise ValueError('timestamps require an ISO 8601 date, time and offset')
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        raise ValueError('invalid timestamp') from None


def _identifier(value: object, *, model: bool = False) -> bool:
    return isinstance(value, str) and len(value) <= 128 and not _SECRET.search(value) and all(
        _ID.fullmatch(part) and part not in {'.', '..'} for part in (value.split('/') if model else (value,))
    )


def _safe_path(value: object) -> bool:
    return isinstance(value, str) and len(value) <= 160 and not _SECRET.search(value) and all(
        _PART.fullmatch(part) and part not in {'.', '..'} and not _PRIVATE_FILE.match(part)
        and not part.lower().endswith(('.pem', '.key', '.p12', '.pfx', '.jks')) for part in value.split('/')
    )


@dataclass(frozen=True, slots=True)
class ExecutionEvent:
    """One attempt with host-classified values and normalized, non-secret identifiers."""

    task_id: str
    role: str
    provider: str
    model: str
    complexity: str
    risk: str
    started_at: str
    ended_at: str
    status: str
    validation: str = 'not_run'
    evidence: str = 'unknown'
    tokens: int | None = None
    cost_eur: float | None = None
    retry_count: int = 0
    esc_reason: str | None = None
    files_changed: tuple[str, ...] = ()
    ollama_metrics: tuple[dict, ...] = ()
    strata_metrics: tuple[dict, ...] = ()
    harness: str | None = None

    def __post_init__(self) -> None:
        if not all(_identifier(value) for value in (self.task_id, self.role, self.provider)) or not _identifier(self.model, model=True):
            raise ValueError('invalid event identifier')
        for name, value, allowed in (
            ('complexity', self.complexity, {'small', 'medium', 'complex', 'large'}),
            ('risk', self.risk, {'none', 'low', 'medium', 'high', 'critical'}),
            ('status', self.status, _STATUSES), ('validation', self.validation, _VALIDATIONS),
            ('evidence', self.evidence, EVIDENCE),
        ):
            if not isinstance(value, str) or value not in allowed:
                raise ValueError(f'invalid event {name}')
        if self.esc_reason is not None and (not isinstance(self.esc_reason, str) or self.esc_reason not in _REASONS):
            raise ValueError('invalid escalation reason code')
        if _timestamp(self.ended_at) < _timestamp(self.started_at):
            raise ValueError('end time precedes start time')
        if type(self.retry_count) is not int or not 0 <= self.retry_count <= 100:
            raise ValueError('invalid retry count')
        if self.tokens is not None and (type(self.tokens) is not int or not 0 <= self.tokens <= 10**12):
            raise ValueError('invalid token count')
        if self.cost_eur is not None and (type(self.cost_eur) not in {int, float} or not 0 <= self.cost_eur <= 10**9):
            raise ValueError('invalid reported EUR cost')
        if self.evidence == 'unknown' and (self.tokens is not None or self.cost_eur is not None):
            raise ValueError('unknown evidence cannot carry measurements')
        if not isinstance(self.files_changed, (tuple, list)) or len(self.files_changed) > 64 or not all(
            _safe_path(path) for path in self.files_changed
        ):
            raise ValueError('invalid changed-file inventory')
        object.__setattr__(self, 'files_changed', tuple(sorted(set(self.files_changed))))
        if (not isinstance(self.ollama_metrics, (tuple, list)) or len(self.ollama_metrics) > 16
                or (self.ollama_metrics and (self.provider != 'ollama' or self.evidence == 'unknown'))):
            raise ValueError('invalid Ollama metrics')
        durations = {'load_duration', 'prompt_eval_duration', 'eval_duration', 'total_duration'}
        counts = {'prompt_eval_count', 'eval_count'}
        for row in self.ollama_metrics:
            if not isinstance(row, dict) or set(row) - (durations | counts | {'digest', 'tokens_per_second', 'done_reason'}):
                raise ValueError('invalid Ollama metric fields')
            for key, value in row.items():
                if key in durations:
                    valid = type(value) is int and 0 <= value <= 10**15
                elif key in counts:
                    valid = type(value) is int and 0 <= value <= 4096
                elif key == 'tokens_per_second':
                    valid = type(value) in (int, float) and 0 <= value <= 10**13
                elif key == 'digest':
                    valid = isinstance(value, str) and re.fullmatch(r'(?:sha256:)?[0-9a-f]{64}', value)
                else:
                    valid = value in ('stop', 'length', 'load', 'unload')
                if not valid:
                    raise ValueError('invalid Ollama measurement')
        object.__setattr__(self, 'ollama_metrics', tuple(dict(row) for row in self.ollama_metrics))
        if self.harness not in (None, 'startup', 'software', 'marketing'):
            raise ValueError('invalid harness label')
        if (not isinstance(self.strata_metrics, (tuple, list)) or len(self.strata_metrics) > 16
                or (self.strata_metrics and (self.provider != 'strata' or self.evidence == 'unknown'))):
            raise ValueError('invalid Strata metrics')
        counts = {'prompt_tokens', 'completion_tokens', 'reasoning_tokens'}
        rates = {'latency_seconds', 'generation_tokens_per_second'}
        for row in self.strata_metrics:
            if not isinstance(row, dict) or set(row) - (counts | rates | {'finish_reason'}):
                raise ValueError('invalid Strata metric fields')
            for key, value in row.items():
                if key in counts:
                    valid = type(value) is int and 0 <= value <= 8192
                elif key in rates:
                    valid = type(value) in (int, float) and 0 <= value <= 10**9
                else:
                    valid = value in ('stop', 'length', 'content_filter', 'tool_calls')
                if not valid:
                    raise ValueError('invalid Strata measurement')
        object.__setattr__(self, 'strata_metrics', tuple(dict(row) for row in self.strata_metrics))


def _open_log(path: Path, flags: int) -> int:
    fd = os.open(path, flags | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    info = os.fstat(fd)
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        os.close(fd)
        raise ValueError('telemetry needs a regular unlinked-to file')
    return fd


def append_event(path: Path, event: ExecutionEvent) -> None:
    """Append one JSONL record to an existing trusted run directory (Linux/POSIX)."""
    if not isinstance(event, ExecutionEvent):
        raise TypeError('expected an ExecutionEvent')
    fields = asdict(event)
    for optional in ('ollama_metrics', 'strata_metrics', 'harness'):
        if not fields[optional]:
            fields.pop(optional)
    payload = (json.dumps(fields, separators=(',', ':'), allow_nan=False) + '\n').encode('utf-8')
    if len(payload) > _MAX_EVENT_BYTES:
        raise ValueError('event exceeds record byte limit')
    fd = _open_log(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND)
    try:
        if os.fstat(fd).st_mode & 0o077:
            raise ValueError('telemetry log permissions must be private')
        if os.write(fd, payload) != len(payload):
            raise OSError('incomplete telemetry record write')
        os.fsync(fd)
    finally:
        os.close(fd)


def read_events(path: Path) -> Iterator[ExecutionEvent]:
    """Yield validated events or fail on a malformed/truncated record, without echoing it."""
    with os.fdopen(_open_log(path, os.O_RDONLY), 'rb') as log:
        number = 0
        while line := log.readline(_MAX_EVENT_BYTES + 1):
            number += 1
            try:
                if len(line) > _MAX_EVENT_BYTES or not line.endswith(b'\n'):
                    raise ValueError
                yield ExecutionEvent(**json.loads(line))
            except (TypeError, ValueError, UnicodeError, RecursionError):
                raise ValueError(f'invalid telemetry record on line {number}') from None


def summarize_usage(events: Iterable[ExecutionEvent]) -> list[dict[str, object]]:
    """Group distinct tasks and measured attempt tokens by provider/model independently."""
    grouped = defaultdict(list)
    for event in events:
        if not isinstance(event, ExecutionEvent):
            raise TypeError('expected an ExecutionEvent')
        grouped[event.provider, event.model].append(event)
    result = []
    for (provider, model), group in sorted(grouped.items()):
        measured = [row for row in group if row.evidence == 'measured']
        counts = {f'{kind}_tasks': len({row.task_id for row in group if row.evidence == kind}) for kind in sorted(EVIDENCE)}
        tokens = [row.tokens for row in measured if row.tokens is not None]
        costs = [row.cost_eur for row in measured if row.cost_eur is not None]
        failed = {'failed', 'invalid', 'rejected'}
        finished = [row for row in measured if row.status in failed | {'proposed', 'ready', 'succeeded', 'validated'}]
        failures = sum(row.status in failed for row in finished)
        duration_ms = sum((_timestamp(row.ended_at) - _timestamp(row.started_at)).total_seconds() * 1000 for row in finished)
        result.append({
            'measured_failed_attempts': failures if finished else None,
            'measured_failure_rate': failures / len(finished) if finished else None,
            'mean_latency_ms': round(duration_ms / len(finished), 3) if finished else None,
            'provider': provider, 'model': model, **counts, 'measured_tokens': sum(tokens) if tokens else None,
            'token_samples': len(tokens), 'measured_attempts': len(measured),
            'reported_cost_eur': sum(costs) if costs else None, 'cost_samples': len(costs),
        })
    return result
