"""Fixed offline Bubblewrap diagnostic, not a worker launcher or an isolation grant."""

from dataclasses import dataclass
import json
import os
from pathlib import Path
import platform
import re

import subprocess

from ..adapters.transport import capture_local


_SCHEMA = 'harness-isolation-probe/v1'
_NAMESPACES = ('mnt', 'pid', 'net', 'user')
_CHECKS = (
    'runtime_read_only', 'private_tmp', 'restricted_mounts', 'no_host_paths',
    'minimal_environment', 'loopback_only', 'privileges_dropped',
)
_OUTPUT_LIMIT = 4096
_ENV_NAME = re.compile(r'[A-Za-z_][A-Za-z0-9_]{0,63}\Z')
# Bind only the runtime subtrees a stdlib Python needs. A recursive bind of /usr would also expose
# host submounts such as WSL's /usr/lib/wsl/drivers (9p to Windows) and kernel module overlays.
# The interpreter inside is the one of the distribution, whatever Python runs the factory.
def _runtime():
    """The runtime folders of this distribution: multiarch (Debian, Ubuntu) first, then /usr/lib64 (Fedora, openSUSE, Arch)."""
    python = re.search(r'python(3\.\d+)\Z', os.path.realpath('/usr/bin/python3'))
    paths = ('/usr/bin', f'/usr/lib/{platform.machine()}-linux-gnu', f'/usr/lib/python{python[1] if python else "3"}', '/usr/lib64')
    return tuple(path for path in paths if os.path.isdir(path))


RUNTIME_BINDS = _runtime()

# Run only this reviewed diagnostic. No task bytes are passed to this interpreter.
_PROBE = '''import json
import os

namespaces = {kind: os.readlink('/proc/self/ns/' + kind) for kind in ('mnt', 'pid', 'net', 'user')}
with open('/proc/self/mountinfo', encoding='ascii') as handle:
    rows = [line.split() for line in handle]
mounts = {row[4]: row[row.index('-') + 1] for row in rows}
with open('/proc/net/dev', encoding='ascii') as handle:
    interfaces = {line.split(':', 1)[0].strip() for line in list(handle)[2:]}
with open('/proc/self/status', encoding='ascii') as handle:
    status = {line.split(':', 1)[0]: line.split(':', 1)[1].strip() for line in handle if ':' in line}
runtime = RUNTIME
# bwrap --clearenv keeps PWD by design (man bwrap) and points it at the sandbox working directory.
# Allow exactly that value; every other variable must be the three fixed ones. Report names only.
expected = {'HOME': '/tmp', 'PATH': '/usr/bin', 'LC_ALL': 'C'}
allowed = dict(expected, PWD=os.getcwd())
env = dict(os.environ)
environment = {'unexpected': sorted(set(env) - set(allowed))[:16], 'missing': sorted(set(expected) - set(env)),
               'mismatched': sorted(name for name in env if name in allowed and env[name] != allowed[name])}
checks = {
    'runtime_read_only': all(os.statvfs(path).f_flag & os.ST_RDONLY for path in ('/usr', *runtime)),
    'private_tmp': mounts.get('/tmp') == 'tmpfs' and os.getcwd() == '/tmp',
    'restricted_mounts': mounts.get('/') == 'tmpfs' and mounts.get('/proc') == 'proc'
        and mounts.get('/usr') == 'tmpfs' and all(path in mounts for path in runtime)
        and all(path in {'/', '/usr', '/tmp', '/proc', *runtime} or path.startswith('/proc/') for path in mounts),
    'no_host_paths': not any(os.path.lexists(path) for path in (
        '/home', '/root', '/workspace', '/mnt', '/run', '/var/run/docker.sock', '/etc/ssh',
    )),
    'minimal_environment': not any(environment.values()),
    'loopback_only': interfaces == {'lo'},
    'privileges_dropped': status.get('NoNewPrivs') == '1'
        and all(int(status.get(key, '1'), 16) == 0 for key in ('CapEff', 'CapPrm', 'CapAmb')),
}
print(json.dumps({'schema': 'harness-isolation-probe/v1', 'namespaces': namespaces, 'checks': checks,
                  'environment': environment}))'''.replace(
    'runtime = RUNTIME', 'runtime = ' + repr(RUNTIME_BINDS))


@dataclass(frozen=True, slots=True)
class ProbeResult:
    """Observations only; success does not authorize or certify a worker."""

    status: str
    reason: str
    checks: tuple[str, ...] = ()
    environment: tuple[str, ...] = ()  # 'unexpected:NAME' / 'missing:NAME' / 'mismatched:NAME'; never values


def runtime_mounts() -> tuple[str, ...]:
    """Fixed hardened prefix shared by the probe and the isolated runner: read-only runtime, no host paths."""
    binds = []
    for path in RUNTIME_BINDS:
        binds += ['--ro-bind', path, path]
    return (
        '/usr/bin/bwrap', '--unshare-all', '--unshare-user', '--disable-userns',
        '--die-with-parent', '--new-session', '--cap-drop', 'ALL', '--clearenv',
        '--setenv', 'HOME', '/tmp', '--setenv', 'PATH', '/usr/bin', '--setenv', 'LC_ALL', 'C',
        '--tmpfs', '/usr', *binds, '--remount-ro', '/usr', '--symlink', 'usr/lib', '/lib',
        '--symlink', 'usr/lib64', '/lib64', '--proc', '/proc',
        '--size', '8388608', '--tmpfs', '/tmp',
    )


def probe_plan() -> tuple[str, ...]:
    """Return the complete, invariant argv for reviewing this diagnostic."""
    return (*runtime_mounts(), '--chdir', '/tmp', '--', '/usr/bin/python3', '-I', '-S', '-B', '-c', _PROBE)


def _host_namespaces() -> dict[str, str]:
    return {kind: os.readlink(f'/proc/self/ns/{kind}') for kind in _NAMESPACES}


def _valid_namespaces(value: object) -> bool:
    return isinstance(value, dict) and set(value) == set(_NAMESPACES) and all(
        isinstance(value[kind], str) and re.fullmatch(rf'{kind}:\[[1-9][0-9]{{0,19}}\]', value[kind])
        for kind in _NAMESPACES
    )


def _unique(pairs):
    fields = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError('duplicate probe field')
        fields[key] = value
    return fields


def _observation(raw: str) -> dict:
    if len(raw.encode('utf-8')) > _OUTPUT_LIMIT:
        raise ValueError('probe report too large')
    value = json.loads(raw, object_pairs_hook=_unique)
    if not isinstance(value, dict) or set(value) != {'schema', 'namespaces', 'checks', 'environment'} or value['schema'] != _SCHEMA:
        raise ValueError('invalid probe report')
    checks = value['checks']
    if not isinstance(checks, dict) or set(checks) != set(_CHECKS) or any(type(flag) is not bool for flag in checks.values()):
        raise ValueError('invalid probe checks')
    environment = value['environment']
    if (not isinstance(environment, dict) or set(environment) != {'unexpected', 'missing', 'mismatched'}
            or any(not isinstance(names, list) or len(names) > 16
                   or not all(isinstance(n, str) and _ENV_NAME.fullmatch(n) for n in names) for names in environment.values())
            or checks['minimal_environment'] == any(environment.values())):
        raise ValueError('invalid probe environment report')
    return value


def run_probe(*, timeout=10) -> ProbeResult:
    """Run only the diagnostic; the caller owns host startup approval and trust."""
    if type(timeout) not in (int, float) or not 0 < timeout <= 30:
        raise ValueError('invalid probe timeout')
    try:
        parent = _host_namespaces()
    except OSError:
        return ProbeResult('blocked', 'parent-namespaces-unverified')
    if not _valid_namespaces(parent):
        return ProbeResult('blocked', 'parent-namespaces-unverified')
    try:
        process = capture_local(probe_plan(), Path('/'), timeout=timeout, output_limit=_OUTPUT_LIMIT)
    except OSError:
        return ProbeResult('blocked', 'sandbox-execution-failed')
    if process.failure is not None:
        reason = {'timeout': 'probe-timeout', 'provider-unavailable': 'launcher-unavailable',
                  'invalid-output': 'invalid-probe-output'}.get(process.failure, 'sandbox-execution-failed')
        return ProbeResult('blocked', reason)
    if process.exit_code != 0:
        return ProbeResult('blocked', 'sandbox-execution-failed')
    try:
        value = _observation(process.stdout)
    except (ValueError, RecursionError):
        return ProbeResult('blocked', 'invalid-probe-output')
    child = value['namespaces']
    if not _valid_namespaces(child) or any(child[kind] == parent[kind] for kind in _NAMESPACES):
        return ProbeResult('blocked', 'namespace-separation-unverified')
    failed = tuple(sorted(name for name, passed in value['checks'].items() if not passed))
    if failed:
        names = tuple(f'{kind}:{name}' for kind, names in sorted(value['environment'].items()) for name in names)
        return ProbeResult('blocked', 'isolation-checks-failed', failed, names)  # names only, never values
    return ProbeResult('observed', 'offline-probe-passed', ('namespace_separation', *_CHECKS))


def diagnose(*, timeout=10) -> dict:
    """Read-only diagnostic: run the same probe and return exit code, bounded stdout/stderr and host submounts."""
    with open('/proc/self/mountinfo', encoding='utf-8') as handle:
        host = sorted({line.split()[4] for line in handle if line.split()[4].startswith('/usr/')})
    try:
        done = subprocess.run(probe_plan(), cwd='/', capture_output=True, timeout=timeout, check=False,
                              env={'PATH': '/usr/bin', 'LC_ALL': 'C'})
        outcome = {'exit_code': done.returncode, 'stdout': done.stdout.decode('utf-8', 'replace')[:_OUTPUT_LIMIT],
                   'stderr': done.stderr.decode('utf-8', 'replace')[:_OUTPUT_LIMIT]}
    except (OSError, subprocess.TimeoutExpired) as error:
        outcome = {'exit_code': None, 'stdout': '', 'stderr': type(error).__name__}
    result = run_probe(timeout=timeout)
    return {'host_usr_submounts': host, 'runtime_binds': list(RUNTIME_BINDS), **outcome,
            'probe': {'status': result.status, 'reason': result.reason, 'checks': list(result.checks),
                      'environment': list(result.environment)}}


def main() -> int:
    """Print the diagnostic; exit 0 only when the probe passes, so a blocked isolation can never look accepted."""
    report = diagnose()
    report['stdout'] = '[omitted: parsed into probe]' if report['probe']['status'] == 'observed' else report['stdout']
    print(json.dumps(report, indent=2))
    return 0 if report['probe']['status'] == 'observed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
