"""Run fixed Python (or, optionally, Node) entry points of an approved MVP inside the verified Bubblewrap isolation.

Fail closed: nothing runs unless the isolation probe passes in the same process. The app tree is
mounted read-only at /app, the network namespace has only loopback, the environment is minimal,
capabilities are dropped and only the runtime subtrees of /usr are visible.
"""

from functools import lru_cache
import os
from pathlib import Path
import re
import resource
import shutil
import stat
import subprocess
import tempfile

from .isolation import run_probe, runtime_mounts

_LIMIT = 65_536
_NODE = (22, 8)  # node:test run() with isolation "none"
_NODE_PATH = '/opt/node'


@lru_cache(maxsize=1)
def find_node():
    """Host Node binary (PATH, /usr/bin or nvm) that is new enough, or None. Only its own bytes are ever bound."""
    versions = Path.home() / '.nvm/versions/node'
    found = [os.environ.get('FACTORY_NODE'), shutil.which('node'), '/usr/bin/node', '/usr/local/bin/node', *sorted(versions.glob('v*/bin/node'), reverse=True)]
    for raw in filter(None, found):
        try:
            path = Path(raw).resolve(strict=True)
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_uid not in (0, os.getuid()) or info.st_mode & 0o022:
                continue
            done = subprocess.run([str(path), '--version'], stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                  timeout=10, cwd='/', env={'PATH': '/usr/bin', 'LC_ALL': 'C'}, check=False)
        except (OSError, subprocess.SubprocessError, UnicodeError):
            continue
        version = re.fullmatch(r'v(\d+)\.(\d+)\.\d+\s*', done.stdout)
        if done.returncode == 0 and version and tuple(map(int, version.groups())) >= _NODE:
            return path
    return None


def plan(app_dir, script, *, node=None):
    """Complete argv for review: the hardened probe prefix plus a read-only /app and one fixed script."""
    prefix = (*runtime_mounts(), '--ro-bind', str(app_dir), '/app')
    if node is None:
        return (*prefix, '--chdir', '/app', '--', '/usr/bin/python3', '-I', '-S', '-B', f'/app/{script}')
    return (*prefix, '--ro-bind', str(node), _NODE_PATH, '--chdir', '/app', '--',
            _NODE_PATH, '--max-old-space-size=256', f'/app/{script}')


def _limits(seconds):
    def apply():
        resource.setrlimit(resource.RLIMIT_CPU, (seconds, seconds))
        resource.setrlimit(resource.RLIMIT_FSIZE, (_LIMIT * 16, _LIMIT * 16))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_AS, (2 << 30, 2 << 30))
    return apply


def run(app_dir, script, *, timeout=60, probe=run_probe, runner='python'):
    app_dir = Path(app_dir)
    info = app_dir.lstat()
    if not stat.S_ISDIR(info.st_mode) or not (app_dir / script).is_file() or '/' in script:
        raise ValueError('expected an app directory and a top-level script')
    if runner not in ('python', 'node'):
        raise ValueError('unknown isolated runner')
    node = find_node() if runner == 'node' else None
    if runner == 'node' and node is None:
        return {'status': 'unavailable', 'reason': 'node-not-found'}
    checked = probe()
    if checked.status != 'observed':
        return {'status': 'blocked', 'reason': checked.reason, 'checks': list(checked.checks)}
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        try:
            done = subprocess.run(plan(app_dir.resolve(), script, node=node), stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                                  cwd='/', env={'PATH': '/usr/bin', 'LC_ALL': 'C'}, timeout=timeout,
                                  preexec_fn=_limits(timeout), start_new_session=True, check=False)
            code, status = done.returncode, 'completed'
        except subprocess.TimeoutExpired:
            code, status = None, 'timeout'
        out.seek(0); err.seek(0)
        return {'status': status, 'exit_code': code, 'isolation': checked.reason,
                'stdout': out.read(_LIMIT).decode('utf-8', 'replace'), 'stderr': err.read(_LIMIT).decode('utf-8', 'replace')}
