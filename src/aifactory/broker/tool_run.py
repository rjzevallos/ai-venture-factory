"""Run a professional tool (engine, browser, CAD kernel) on generated files inside the verified Bubblewrap isolation.

Same mount prefix and probe as sandbox_run: no network, no host paths, no inherited environment. What a tool needs on top
is explicit: its own read-only folder, read-only fonts, a private output folder, more memory and, only when asked, a virtual
display that lives and dies inside the sandbox (the founder's desktop is never reachable). Fixed argv lists, never a shell.
"""

import json
import os
from pathlib import Path
import re
import resource
import stat
import subprocess
import tempfile

from .isolation import run_probe, runtime_mounts

_LOG = 24_000
_SHARE = ('/usr/share/fonts', '/usr/share/fontconfig', '/usr/share/glvnd', '/usr/share/X11/locale', '/etc/fonts')
_GUEST = re.compile(r'/opt/[a-z][a-z0-9-]{0,31}\Z')
_NAME = re.compile(r'[A-Z][A-Z0-9_]{0,40}\Z')

# Fixed program inside the sandbox: starts the display if asked, runs each step and prints one JSON line.
_SUPERVISOR = r'''
import json, os, select, subprocess, sys, time
spec = json.loads(sys.stdin.read())
os.dup2(os.open('/dev/null', os.O_RDONLY), 0)  # what was asked cannot be read again through /proc
env, rows, screen = dict(os.environ), [], None
if spec['display']:
    base = '/opt/display/usr'
    ready, told = os.pipe()
    screen = subprocess.Popen(['/usr/bin/Xvfb', '-displayfd', str(told), '-screen', '0', '1280x720x24', '-nolisten', 'tcp',
                               '-xkbdir', base + '/share/X11/xkb'], pass_fds=[told], stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              env={**env, 'LD_LIBRARY_PATH': base + '/lib/x86_64-linux-gnu'})
    os.close(told)
    number = os.read(ready, 16).decode().strip() if select.select([ready], [], [], 15)[0] else ''
    if not number:
        print(json.dumps({'display': False, 'steps': []}))
        sys.exit(0)
    env['DISPLAY'] = ':' + number
def tail(path):
    with open(path, 'rb') as handle:
        handle.seek(max(0, os.path.getsize(path) - spec['log']))
        return handle.read().decode('utf-8', 'replace')
for index, step in enumerate(spec['steps']):
    log, started = '/tmp/step-%d.log' % index, time.monotonic()
    with open(log, 'wb') as out:
        try:
            code = subprocess.run(step['argv'], input=step.get('stdin', '').encode(), stdout=out, stderr=subprocess.STDOUT, env=env,
                                  timeout=step['timeout']).returncode
        except subprocess.TimeoutExpired:
            code = 'timeout'
        except OSError as error:
            code = 'not-started: ' + type(error).__name__
    rows.append({'name': step['name'], 'exit_code': code, 'seconds': round(time.monotonic() - started, 2), 'log': tail(log)})
    if code != 0 and step.get('required', True):
        break
if screen:
    screen.kill()
print(json.dumps({'display': bool(screen), 'steps': rows}))
'''


def _limits(memory, file_bytes):
    def apply():
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_FSIZE, (file_bytes, file_bytes))
        resource.setrlimit(resource.RLIMIT_DATA, (memory, memory))
    return apply


def plan(work, out, binds=(), *, display=None, env=None, writable=False):
    """Complete argv for review. `binds` are (host folder, /opt/<name>) pairs; `display` is the folder of the virtual display."""
    prefix = list(runtime_mounts())
    at = prefix.index('--size')
    prefix[at + 1] = str(512 << 20)
    seal = prefix.index('--remount-ro')  # everything below /usr has to be mounted before it becomes read-only
    extra = [part for path in _SHARE if os.path.isdir(path) for part in ('--ro-bind', path, path)]
    if display is not None:
        first = prefix.index('/usr/bin', prefix.index('--tmpfs')) - 1  # its programs (xkbcomp has a fixed path) over /usr/bin
        prefix[first:first + 3] = ['--overlay-src', '/usr/bin', '--overlay-src', str(Path(display) / 'usr/bin'), '--ro-overlay', '/usr/bin']
        seal = prefix.index('--remount-ro')
        binds = (*binds, (display, '/opt/display'))
    prefix[seal:seal] = extra
    for host, guest in binds:
        if not _GUEST.fullmatch(guest):
            raise ValueError('a tool is mounted under /opt/<name> only')
        prefix += ['--ro-bind', str(host), guest]
    for key, value in {'LIBGL_ALWAYS_SOFTWARE': '1', **(env or {})}.items():
        if not _NAME.fullmatch(key):
            raise ValueError('invalid tool variable')
        prefix += ['--setenv', key, value]
    return (*prefix, '--symlink', 'usr/bin', '/bin', '--dev', '/dev', '--bind' if writable else '--ro-bind', str(work), '/work', '--bind', str(out), '/out',
            '--remount-ro', '/', '--chdir', '/work', '--', '/usr/bin/python3', '-I', '-S', '-B', '-c', _SUPERVISOR)


def run(steps, *, work, out, binds=(), display=None, env=None, writable=False, timeout=180, memory=6 << 30,
        file_bytes=512 << 20, probe=run_probe):
    """Run fixed steps ({name, argv, timeout[, required, stdin]}). Nothing starts unless the isolation probe passes now."""
    for folder in (work, out):
        if not stat.S_ISDIR(Path(folder).lstat().st_mode):
            raise ValueError('expected real folders')
    checked = probe()
    if checked.status != 'observed':
        return {'status': 'blocked', 'reason': checked.reason, 'steps': []}
    request = json.dumps({'display': display is not None, 'log': _LOG, 'steps': steps}).encode()
    with tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr, tempfile.TemporaryFile() as source:
        source.write(request)
        source.seek(0)
        try:
            done = subprocess.run(plan(Path(work).resolve(), Path(out).resolve(), binds, display=display, env=env, writable=writable),
                                  stdin=source, stdout=stdout, stderr=stderr, cwd='/', env={'PATH': '/usr/bin', 'LC_ALL': 'C'},
                                  timeout=timeout, preexec_fn=_limits(memory, file_bytes), start_new_session=True, check=False)
        except subprocess.TimeoutExpired:
            return {'status': 'timeout', 'reason': f'the tool did not finish in {timeout} s', 'steps': []}
        stdout.seek(0); stderr.seek(0)
        try:
            report = json.loads(stdout.read(2_000_000).decode('utf-8', 'replace').strip().rpartition('\n')[2])
        except ValueError:
            return {'status': 'failed', 'reason': (stderr.read(600).decode('utf-8', 'replace') or f'exit code {done.returncode}').strip(),
                    'steps': []}
    if display is not None and not report['display']:
        return {'status': 'failed', 'reason': 'the virtual display did not start', 'steps': []}
    return {'status': 'completed', 'isolation': checked.reason, 'steps': report['steps']}
