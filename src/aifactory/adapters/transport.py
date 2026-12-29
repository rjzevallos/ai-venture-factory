"""Bounded local process capture and the trusted isolated-transport interface."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
import json
import os
from pathlib import Path
import selectors
import signal
import subprocess
import time

from ..authorization import Workspace, contains_secret


MAX_OUTPUT = 512_000


@dataclass(frozen=True)
class Command:
    argv: tuple[str, ...]
    workspace: Path
    timeout: float
    stdin: str = ""
    write_artifacts: Mapping[str, str] = field(default_factory=dict)
    read_artifacts: tuple[str, ...] = ()
    allow_workspace_writes: bool = False
    # Exact additional (HTTPS host, port) constraints when specified. Empty is offline; None grants nothing.
    https_egress: tuple[tuple[str, int], ...] | None = None


@dataclass(frozen=True)
class ProcessResult:
    exit_code: int | None
    stdout: str
    artifacts: Mapping[str, str] = field(default_factory=dict)
    failure: str | None = None


@dataclass(frozen=True)
class ProviderResult:
    status: str
    proposal_json: str | None = None
    tokens: int | None = None
    cost_micros: int | None = None
    retry_after_ms: int | None = None
    quota_classification: str | None = None


# Only a trusted host may supply this dependency. The CLI has no facility to do so.
# Implementations must enforce a fresh scratch area, read-only snapshot, OS-backed
# confinement, timeout and output limits. Egress requirements do not grant access:
# a live transport must independently enforce the exact HTTPS destinations and
# credential scope, or return network-not-authorized without starting the client.
IsolatedTransport = Callable[[Command], ProcessResult]


def approved_payload(workspace: Workspace, payload: str) -> bool:
    # Detection is defense in depth, never a way to declassify a requested operation.
    return (workspace.scope == "prototype" and workspace.synthetic and isinstance(payload, str)
            and 0 < len(payload) <= 8_000 and "\0" not in payload and not contains_secret(payload))


def run_isolated(transport: IsolatedTransport, command: Command) -> ProcessResult:
    try:
        output = transport(command)
    except TimeoutError:
        return ProcessResult(None, "", failure="timeout")
    except PermissionError:
        return ProcessResult(None, "", failure="unauthorized-filesystem")
    except OSError:
        return ProcessResult(None, "", failure="provider-unavailable")
    if not isinstance(output, ProcessResult) or not isinstance(output.stdout, str) or len(output.stdout) > MAX_OUTPUT:
        return ProcessResult(None, "", failure="invalid-output")
    accepted_failures = {None, "timeout", "unauthorized-filesystem", "isolation-unverified", "network-not-authorized", "provider-unavailable", "invalid-output"}
    if ((output.failure is not None and not isinstance(output.failure, str)) or output.failure not in accepted_failures
            or not isinstance(output.artifacts, Mapping) or (output.exit_code is not None and type(output.exit_code) is not int)):
        return ProcessResult(None, "", failure="invalid-output")
    return output


def events_of(result: ProcessResult):
    if result.failure:
        return result.failure, ()
    events = []
    try:
        for line in result.stdout.splitlines():
            if not line.strip():
                continue
            value = json.loads(line)
            if not isinstance(value, dict) or not isinstance(value.get("type"), str):
                return "invalid-output", ()
            events.append(value)
    except (ValueError, RecursionError):
        return ("invalid-output" if result.exit_code == 0 else "provider-unavailable"), ()
    for event in events:
        if event.get("type") not in {"error", "turn.failed", "session.error"}:
            continue
        error = event.get("error")
        error = error if isinstance(error, dict) else {}
        inner = error.get("data")
        inner = inner if isinstance(inner, dict) else {}
        code = str(error.get("code") or inner.get("code") or "").lower().replace("_", "-")
        if code in {"quota-exhausted", "usage-limit-reached", "insufficient-quota"}:
            return "quota-exhausted", ()
        if code in {"rate-limit", "rate-limit-exceeded"}:
            return "rate-limit", ()
        if code in {"model-unavailable", "model-not-found"}:
            return "model-unavailable", ()
        return "provider-unavailable", ()
    return (None if result.exit_code == 0 else "provider-unavailable"), tuple(events)


def token_pair(record: object, names: tuple[str, str]) -> int | None:
    if not isinstance(record, dict):
        return None
    values = tuple(record.get(name) for name in names)
    return sum(values) if all(type(x) is int and 0 <= x <= 10**12 for x in values) else None


def capture_local(argv: tuple[str, ...], workspace: Path, *, timeout: float, output_limit: int = MAX_OUTPUT) -> ProcessResult:
    """For a hard-coded trusted local command only. Not a provider transport or sandbox."""
    if not argv or not Path(argv[0]).is_absolute() or not 0 < timeout <= 600 or not 0 < output_limit <= MAX_OUTPUT:
        raise ValueError("invalid-local-command")
    try:
        process = subprocess.Popen(argv, cwd=workspace, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, start_new_session=True, close_fds=True,
                                   env={"PATH":"/usr/bin:/bin", "LC_ALL":"C.UTF-8", "PYTHONDONTWRITEBYTECODE":"1"})
    except OSError:
        return ProcessResult(None, "", failure="provider-unavailable")
    deadline = time.monotonic() + timeout
    result = bytearray()
    count = 0
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ)
            selector.register(process.stderr, selectors.EVENT_READ)
            while selector.get_map():
                left = deadline - time.monotonic()
                if left <= 0:
                    raise TimeoutError
                for item, _ in selector.select(left):
                    block = os.read(item.fd, 8192)
                    if not block:
                        selector.unregister(item.fileobj)
                        continue
                    count += len(block)
                    if count > output_limit:
                        return ProcessResult(None, "", failure="invalid-output")
                    if item.fileobj is process.stdout:
                        result.extend(block)
        status = process.wait(timeout=max(0, deadline - time.monotonic()))
        return ProcessResult(status, result.decode("utf-8", errors="strict"))
    except (TimeoutError, subprocess.TimeoutExpired):
        return ProcessResult(None, "", failure="timeout")
    except (OSError, UnicodeError):
        return ProcessResult(None, "", failure="invalid-output")
    finally:
        if process.returncode is None:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
        process.stdout.close()
        process.stderr.close()
