"""Professional tools of the factory: which exist here, which can be installed from their official source, and what they prove.

One `Adapter` per tool. To add one, write its functions and call `register(...)`: nothing else lists tools. Detection keeps
Windows and Linux apart and never takes a launcher for an editor. Downloads have a fixed official URL and a digest pinned
here (or the signed Ubuntu package index); no command ever comes from a skill, a web page or a model. Checks run generated
files only inside the verified isolation (broker/tool_run). Installed tools are shared by all projects and read-only for them.
"""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import struct
import subprocess
import tarfile
import tempfile
import urllib.request
import zipfile

from . import settings
from .broker import sandbox_run, tool_run

HOME = settings.HOME / 'toolchains'
WINDOWS = Path('/mnt/c')
_PROBES = settings.DATA / 'tools' / 'probes'
_MANIFEST = 'component.json'
_SPARE = 5 << 30  # bytes that must stay free after an installation
READY, INSTALLABLE, BLOCKED, ABSENT = 'ready', 'installable', 'blocked', 'absent'


class ToolError(ValueError):
    pass


@dataclass(frozen=True)
class Release:
    """One official download. `keep` renames or selects members; without a digest the signed package index is the proof."""
    version: str
    size: int
    url: str = ''
    sha256: str = ''
    kind: str = 'zip'  # zip | appimage | tar | apt
    packages: tuple = ()
    keep: tuple = ()  # (member, name in the installation) pairs for archives where only some members are needed
    program: str = ''


@dataclass(frozen=True)
class Adapter:
    id: str
    name: str
    kind: str
    targets: tuple          # what it can produce: 'windows', 'linux', 'web', '3d-print'...
    licence: str
    official: str
    detect: object          # () -> [{'scope','state','version','path','detail'}]
    cost: str = 'free'
    release: Release = None
    needs: tuple = ()       # other adapters used by the check
    types: tuple = ()       # deliverable types this tool opens, runs and measures
    check: object = None    # (files, plays, out, probe) -> report, see `examine`
    export: object = None
    terms: str = ''         # a condition only the founder can accept


ADAPTERS = {}


def register(adapter):
    if not re.fullmatch(r'[a-z][a-z0-9-]{1,31}', adapter.id) or adapter.id in ADAPTERS:
        raise ToolError(f'invalid or repeated adapter {adapter.id}')
    ADAPTERS[adapter.id] = adapter
    return adapter


def get(tool):
    adapter = ADAPTERS.get(tool) if isinstance(tool, str) else None
    if adapter is None:
        raise ToolError(f'unknown tool {tool!r}; registered: {", ".join(sorted(ADAPTERS))}')
    return adapter


# --- detection -----------------------------------------------------------------------------------------------

def _row(scope, state, version=None, path=None, detail=''):
    return {'scope': scope, 'state': state, 'version': version, 'path': str(path) if path else None, 'detail': detail}


def folder(tool):
    """Folder of the installed release of the factory, or None. The manifest is written last, so it proves completeness."""
    release = get(tool).release
    if release is None:
        return None
    base = HOME / tool / release.version
    try:
        manifest = json.loads((base / _MANIFEST).read_text())
        valid = (manifest['id'] == tool and manifest['version'] == release.version and manifest['sha256'] == release.sha256
                 and all((base / name).stat().st_size == size for name, size in manifest['files'].items()))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None
    return base if valid else None


def _own(tool, others=lambda: ()):
    """Detection of a tool the factory can install: its own copy, then whatever else exists."""
    def detect():
        found, release = folder(tool), ADAPTERS[tool].release
        rows = [_row('linux', READY, release.version, found, 'installed by the factory')] if found else []
        return [*rows, *others()] or [_row('linux', INSTALLABLE, release.version, None,
                                           f'{release.size / 1e6:.0f} MB from {release.url or "the signed Ubuntu package index"}')]
    return detect


def _command(names, arguments=('--version',), pattern=r'(\d+(?:\.\d+)+)'):
    """A Linux program in the usual places, with the version it reports."""
    def detect():
        for name in names:
            path = shutil.which(name) or next((str(p) for p in (Path('/usr/bin') / name, Path.home() / '.local/bin' / name)
                                               if p.is_file()), None)
            if path is None:
                continue
            try:
                done = subprocess.run([path, *arguments], capture_output=True, text=True, timeout=10, stdin=subprocess.DEVNULL,
                                      cwd='/', env={'PATH': '/usr/bin:/bin', 'HOME': '/tmp', 'LC_ALL': 'C'})
            except (OSError, subprocess.SubprocessError, UnicodeError):
                continue
            found = re.search(pattern, done.stdout + done.stderr)
            return [_row('linux', READY if done.returncode == 0 else BLOCKED, found and found[1], path,
                         '' if done.returncode == 0 else 'the program does not run')]
        return [_row('linux', ABSENT)]
    return detect


def _folders(pattern, scope='windows', version=r'(\d+(?:\.\w+)+)'):
    """Installed versions on the Windows side, one folder each. Windows programs are found, never started from here."""
    rows = []
    for path in sorted(WINDOWS.glob(pattern)) if WINDOWS.is_dir() else ():
        found = re.search(version, path.name) or re.search(version, str(path))
        rows.append(_row(scope, READY, found and found[1], path))
    return rows


def _unity():
    rows = []
    for editor in _folders('Program Files/Unity/Hub/Editor/*'):
        program = Path(editor['path']) / 'Editor' / 'Unity.exe'
        modules = Path(editor['path']) / 'Editor/Data/PlaybackEngines'
        names = sorted(p.name for p in modules.iterdir()) if modules.is_dir() else []
        rows.append({**editor, 'state': BLOCKED, 'detail': 'the editor needs a licence activated by the founder; export modules: '
                     + (', '.join(names) or 'none')} if program.is_file() else {**editor, 'state': ABSENT, 'detail': 'folder without editor'})
    if rows:
        return rows
    hub = WINDOWS / 'Program Files/Unity Hub/Unity Hub.exe'
    if (WINDOWS / 'Program Files/Unity Hub').is_dir():
        return [_row('windows', BLOCKED, None, hub, 'only the Hub launcher is installed, without any editor. An editor needs the '
                     'founder to sign in, accept the Unity terms and download several GB')]
    return [_row('windows', ABSENT, None, None, 'neither Hub nor editor')]


def _chromium():
    bases = sorted((Path.home() / '.cache/ms-playwright').glob('chromium_headless_shell-*'), reverse=True)
    for base in bases:
        program = next(base.glob('chrome-headless-shell-*/chrome-headless-shell'), None)
        if program is not None:
            return [_row('linux', READY, base.name.rpartition('-')[2], program.parent, 'build of Playwright')]
    return [_row('linux', ABSENT, None, None, 'install it with: npx playwright install chromium-headless-shell')]


def _node():
    path = sandbox_run.find_node()
    return _command((str(path),))() if path else [_row('linux', ABSENT, None, None, 'Node 22.8 or later was not found')]


def _path(tool):
    """Folder of the first usable Linux installation, for the isolated checks."""
    row = next((r for r in get(tool).detect() if r['state'] == READY and r['scope'] == 'linux' and r['path']), None)
    if row is None:
        return None
    path = Path(row['path'])
    return path if path.is_dir() else path.parent


def status(tool):
    """Every installation found, plus the best state of the tool."""
    adapter = get(tool)
    rows = adapter.detect()
    best = min((r['state'] for r in rows), key=(READY, INSTALLABLE, BLOCKED, ABSENT).index)
    return {'id': tool, 'name': adapter.name, 'kind': adapter.kind, 'state': best, 'targets': list(adapter.targets), 'cost': adapter.cost,
            'licence': adapter.licence, 'official': adapter.official, 'checks': list(adapter.types), 'terms': adapter.terms,
            'found': rows}


def machine():
    """What the platform decision needs to know about this computer; no user names and no private paths."""
    def output(*argv):
        try:
            return subprocess.run(argv, capture_output=True, text=True, timeout=10, stdin=subprocess.DEVNULL).stdout.strip()
        except (OSError, subprocess.SubprocessError, UnicodeError):
            return ''
    memory = re.search(r'MemTotal:\s+(\d+)', Path('/proc/meminfo').read_text())
    gpu = output(shutil.which('nvidia-smi') or '/usr/lib/wsl/lib/nvidia-smi', '--query-gpu=name,memory.total', '--format=csv,noheader')
    system = re.search(r'PRETTY_NAME="([^"]+)"', Path('/etc/os-release').read_text())
    out = {'linux': system[1] if system else 'Linux', 'wsl': WINDOWS.is_dir(), 'cpus': os.cpu_count(),
           'memory_gb': round(int(memory[1]) / 1e6, 1) if memory else None, 'gpu': gpu.split('\n')[0] or None,
           'free_gb': {'linux': round(shutil.disk_usage(Path.home()).free / 1e9)}}
    if WINDOWS.is_dir():
        out['free_gb']['windows'] = round(shutil.disk_usage(WINDOWS).free / 1e9)
    return out


def survey():
    return {'machine': machine(), 'tools': [status(tool) for tool in ADAPTERS if ADAPTERS[tool].kind != 'support']}


# --- installation --------------------------------------------------------------------------------------------

def _download(url, target, size):
    request = urllib.request.Request(url, headers={'User-Agent': 'factory-toolchains'})
    digest, got = sha256(), 0
    with urllib.request.urlopen(request, timeout=60) as reply, open(target, 'xb') as handle:
        if not reply.url.startswith('https://'):
            raise ToolError('the official source left HTTPS')
        while block := reply.read(1 << 20):
            got += len(block)
            if got > size * 1.02 + 1_000_000:
                raise ToolError('the download is larger than the published file')
            digest.update(block)
            handle.write(block)
    return digest.hexdigest()


def _inside(base, name):
    target = (base / name).resolve()
    if base.resolve() not in target.parents:
        raise ToolError('the archive writes outside its folder')
    return target


def _unpack(release, archive, out):
    if release.kind == 'zip':
        with zipfile.ZipFile(archive) as bundle:
            for info in bundle.infolist():
                wanted = dict(release.keep)
                if info.is_dir() or (wanted and info.filename not in wanted):
                    continue
                target = _inside(out, wanted.get(info.filename, info.filename))
                target.parent.mkdir(parents=True, exist_ok=True)
                with bundle.open(info) as source, open(target, 'xb') as handle:
                    shutil.copyfileobj(source, handle)
    elif release.kind == 'tar':
        with tarfile.open(archive) as bundle:
            bundle.extractall(out, filter='data')
        inner = list(out.iterdir())
        if len(inner) == 1 and inner[0].is_dir():
            for path in inner[0].iterdir():
                path.rename(out / path.name)
            inner[0].rmdir()
    elif release.kind == 'appimage':  # its own extractor; the digest was checked before it runs
        archive.chmod(0o700)
        subprocess.run([str(archive), '--appimage-extract'], cwd=out, check=True, timeout=120, stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={'PATH': '/usr/bin:/bin', 'HOME': str(out)})
        for path in (out / 'squashfs-root').iterdir():
            path.rename(out / path.name)
        (out / 'squashfs-root').rmdir()


def install(tool, *, download=_download):
    """Install one free tool from its official source for all projects, or return the copy that is already there."""
    adapter = get(tool)
    release = adapter.release
    if release is None or adapter.cost != 'free' or adapter.terms:
        raise ToolError(f'{adapter.name} is not installed automatically: {adapter.terms or adapter.cost}. Official page: {adapter.official}')
    done = folder(tool)
    if done:
        return {'tool': tool, 'version': release.version, 'state': READY, 'path': str(done), 'installed': False}
    base = HOME / tool
    base.mkdir(mode=0o700, parents=True, exist_ok=True)
    needed = release.size * 3 + _SPARE  # to download it, unpack it and leave the machine able to work
    if shutil.disk_usage(base).free < needed:
        raise ToolError(f'{adapter.name} is installed only with {needed / 1e9:.1f} GB free in {base}')
    work = Path(tempfile.mkdtemp(prefix='.new-', dir=base))
    try:
        out = work / 'files'
        out.mkdir(mode=0o700)
        if release.kind == 'apt':  # apt verifies every package against the signed index of the distribution
            subprocess.run(['apt-get', 'download', *release.packages], cwd=work, check=True, timeout=180, stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env={'PATH': '/usr/bin:/bin', 'LC_ALL': 'C'})
            for package in sorted(work.glob('*.deb')):
                subprocess.run(['dpkg-deb', '-x', str(package), str(out)], check=True, timeout=60, stdin=subprocess.DEVNULL)
        else:
            archive = work / 'download'
            if download(release.url, archive, release.size) != release.sha256:
                raise ToolError(f'the download of {adapter.name} does not match its published digest; nothing was installed')
            _unpack(release, archive, out)
        program = out / release.program if release.program else None
        if program is not None:
            if not program.is_file():
                raise ToolError(f'{adapter.name}: the download does not contain {release.program}')
            program.chmod(0o755)
        files = {str(p.relative_to(out)): p.stat().st_size for p in sorted(out.rglob('*')) if p.is_file() and not p.is_symlink()}
        (out / _MANIFEST).write_text(json.dumps({
            'id': tool, 'version': release.version, 'source': release.url or 'signed Ubuntu package index', 'sha256': release.sha256,
            'licence': adapter.licence, 'at': datetime.now(timezone.utc).replace(microsecond=0).isoformat(), 'files': files}, indent=1) + '\n')
        target = base / release.version
        if target.exists():  # an incomplete copy: `folder` refused it
            target.rename(base / f'.broken-{secrets.token_hex(4)}')
        out.rename(target)
    except (OSError, subprocess.SubprocessError, zipfile.BadZipFile, tarfile.TarError) as error:
        raise ToolError(f'{adapter.name} could not be installed ({type(error).__name__}); nothing was left behind') from None
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return {'tool': tool, 'version': release.version, 'state': READY, 'path': str(base / release.version), 'installed': True}


def ensure(tool):
    """The tool and what it needs, installed when they are free and compatible. Returns one row per component."""
    rows = []
    for part in (*get(tool).needs, tool):
        found = status(part)
        if found['state'] == READY or get(part).release is None:
            if found['state'] != READY:
                detail = '; '.join(r['detail'] for r in found['found'] if r['detail']) or get(part).terms
                raise ToolError(f'{found["name"]} is {found["state"]} and is not installed automatically: {detail}. Official page: {found["official"]}')
            rows.append({'tool': part, 'version': found['found'][0]['version'], 'state': READY, 'installed': False})
        else:
            rows.append(install(part))
    return rows


# --- the script of steps that proves a behaviour ---------------------------------------------------------------

EXPECT = ('changes', 'same', 'increases', 'decreases', 'returns', 'at-least', 'at-most', 'contains')
_STEP = re.compile(r'[a-z][a-z0-9-]{0,31}\Z')
_ACTION = re.compile(r'[A-Za-z][A-Za-z0-9_]{0,40}\Z')
MAX_STEPS = 12  # in the plan that the founder approves
MAX_PLAYED = 24  # with the ones that the quality department adds afterwards to prove what is still open


def play_problems(kind, play, most=MAX_STEPS):
    """Problems of the declared steps of one deliverable. They come from the Director or the evaluator, never the author."""
    if kind == 'cad/openscad':
        ok = (isinstance(play, dict) and play and set(play) <= {'x', 'y', 'z', 'tolerance'}
              and all(type(v) in (int, float) and 0 < v < 1e6 for v in play.values()))
        return [] if ok else ['play of a model is its size in millimetres, for example {"x":40,"y":20,"z":5,"tolerance":0.2}']
    if kind == 'service/python-app':
        return _request_problems(play, most)
    if kind not in PLAYED:
        return [f'only {", ".join(sorted(PLAYED))} have steps to play']
    if not isinstance(play, list) or not 1 <= len(play) <= most:
        return [f'play is a list of 1-{most} steps']
    problems, seen, web = [], set(), kind == 'web/html-app'
    allowed = {'id', 'press', 'seconds', 'target', 'property', 'expect', 'value', 'tolerance'} | ({'click', 'type', 'reload'} if web else {'pad'})
    for n, step in enumerate(play):
        name = f'play[{n}]'
        if not isinstance(step, dict) or not {'id', 'expect'} <= set(step) <= allowed:
            problems.append(f'{name}: needs id and expect, and accepts {", ".join(sorted(allowed))}')
            continue
        texts = [step.get(k, 'x') for k in ('target', 'property', 'click')]
        kind_ok = (isinstance(step['id'], str) and _STEP.fullmatch(step['id']) and step['id'] not in seen and step['expect'] in EXPECT
                   and all(isinstance(t, str) and 0 < len(t) <= 120 and t.isprintable() for t in texts)
                   and type(step.get('seconds', 0.5)) in (int, float) and 0 <= step.get('seconds', 0.5) <= 10
                   and isinstance(step.get('press', []), list) and len(step.get('press', [])) <= 4
                   and all(isinstance(a, str) and _ACTION.fullmatch(a) for a in step.get('press', []))
                   and type(step.get('tolerance', 0)) in (int, float))
        if not kind_ok:
            problems.append(f'{name}: unique id, expect from {", ".join(EXPECT)}, press as a list of names, seconds 0-10')
            continue
        seen.add(step['id'])
        if step.get('reload', True) is not True or 'reload' in step and 'target' not in step:
            problems.append(f'{name}: reload is true and needs a target to look at afterwards')
        if ('target' in step) != ('property' in step):
            problems.append(f'{name}: target and property go together')
        if 'target' not in step and step['expect'] not in ('changes', 'same'):
            problems.append(f'{name}: without a target only the picture is compared: expect changes or same')
        if step['expect'] in ('at-least', 'at-most') and type(step.get('value')) not in (int, float):
            problems.append(f'{name}: {step["expect"]} needs a number in value')
        if step['expect'] == 'contains' and not (isinstance(step.get('value'), str) and step['value']):
            problems.append(f'{name}: contains needs a text in value')
        typed = step.get('type', {'selector': 'x', 'text': 'x'})
        if not (isinstance(typed, dict) and set(typed) == {'selector', 'text'} and all(isinstance(v, str) and 0 < len(v) <= 200 for v in typed.values())):
            problems.append(f'{name}: type is {{"selector":"...","text":"..."}}')
        for control in step.get('pad', []) if isinstance(step.get('pad', []), list) else [None]:
            if not (isinstance(control, dict) and all(type(v) in (int, float) for v in control.values())
                    and (set(control) == {'button'} or set(control) == {'axis', 'value'})):
                problems.append(f'{name}: pad is a list of {{"button":0}} or {{"axis":0,"value":1}}')
    if not problems and any(len(line.encode()) > 330 for line in contract(kind, play)):
        problems.append('play uses too many different names; use fewer steps or shorter names')
    return problems


PLAYED = ('godot/project', 'web/html-app', 'service/python-app')
_REQUEST = re.compile(r'(?:GET|POST|PUT|PATCH|DELETE) /api/[A-Za-z0-9/_{}?=&.:%+-]{1,120}\Z')
_WHO = re.compile(r'[a-z0-9][a-z0-9-]{0,39}\Z')


def _request_problems(play, most=MAX_STEPS):
    """Steps of a service: requests with the status and the text they must have, and restarts. Two customers and one restart are
    always asked for, because those are the two promises that a stored service makes and a picture never shows."""
    if not isinstance(play, list) or not 1 <= len(play) <= most:
        return [f'play is a list of 1-{most} steps']
    problems, seen = [], set()
    for n, step in enumerate(play):
        name, keys = f'play[{n}]', set(step) if isinstance(step, dict) else set()
        if not isinstance(step.get('id') if keys else None, str) or not _STEP.fullmatch(step['id']) or step['id'] in seen:
            problems.append(f'{name}: needs a unique id in lower case')
            continue
        seen.add(step['id'])
        if keys == {'id', 'restart'} and step['restart'] is True:
            continue
        if (not {'id', 'request', 'status'} <= keys <= {'id', 'account', 'request', 'send', 'status', 'has', 'lacks'}
                or not isinstance(step['request'], str) or not _REQUEST.fullmatch(step['request']) or type(step['status']) is not int or not 200 <= step['status'] <= 499
                or not isinstance(step.get('send', {}), dict) or len(json.dumps(step.get('send', {}))) > 1_000 or not _WHO.fullmatch(str(step.get('account', 'one')))
                or any(not isinstance(step.get(k, 'x'), str) or not 0 < len(step.get(k, 'x')) <= 120 for k in ('has', 'lacks'))):
            problems.append(f'{name}: write {{"id","account","request":"POST /api/...","send":{{}},"status":201,"has":"text","lacks":"text"}} or {{"id","restart":true}}')
    if not problems:
        requests = [s for s in play if 'request' in s]
        shared = any('has' in s for s in requests if s.get('account', 'one') != requests[0].get('account', 'one'))
        if len({s.get('account', 'one') for s in requests}) < 2 or not (shared or any('lacks' in s or s['status'] in (403, 404) for s in requests)):
            problems.append('add a second account that must not see (lacks) what the first one saved, or that sees it (has) when the product shares it with everybody')
        late = next((n for n, s in enumerate(play) if s.get('restart')), None)
        if late is None or not any('has' in s for s in play[late:]):
            problems.append('add {"id","restart":true} and after it a request whose answer still has what was saved before')
        if any(len(line.encode()) > 330 for line in contract('service/python-app', play)):
            problems.append('play uses too many different requests or fields; use fewer or shorter names')
    return problems


def contract(kind, play):
    """The names a test will use, for whoever writes the files: at most two lines of 330 bytes."""
    if kind == 'cad/openscad':
        return ['The finished solid is measured, in millimetres: ' + ', '.join(f'{k} {play[k]}' for k in ('x', 'y', 'z') if k in play)
                + f' (tolerance {play.get("tolerance", 0.2)}).']
    if kind == 'service/python-app':
        calls = {}
        for step in play:
            if 'request' in step:
                calls.setdefault(re.sub(r'\?.*', lambda m: re.sub(r'=[^&]*', '', m[0]), step['request']) + (f' {{{", ".join(step["send"])}}}' if step.get('send') else ''),
                                 set()).add(str(step['status']))
        rows, lines = [f'{call} -> {"/".join(sorted(codes))}' for call, codes in calls.items()], ['The factory calls:']
        for row in rows:
            lines[-1:] = [f'{lines[-1]} {row};'] if len(f'{lines[-1]} {row};'.encode()) <= 330 else [lines[-1], f'and {row};']
        return lines if len(lines) <= 3 else ['x' * 331]
    keys = sorted({a for step in play for a in step.get('press', [])})
    read = {}
    for step in play:
        if 'target' in step:
            read.setdefault(step['target'], []).append(step['property'])
    names = '; '.join(f'{target} ({", ".join(dict.fromkeys(props))})' for target, props in read.items())
    if kind == 'godot/project':
        pads = any(step.get('pad') for step in play)
        return [line for line in (
            f'The factory plays the main scene. Input actions, exactly: {", ".join(keys)}.' + (' They also work with a gamepad.' if pads else '') if keys else '',
            f'It reads the first node of these groups (and properties): {names}.' if names else '') if line]
    used = sorted({step['click'] for step in play if 'click' in step} | {step['type']['selector'] for step in play if 'type' in step})
    return [line for line in ('The factory uses the page like a visitor.' + (f' Keys: {", ".join(keys)}.' if keys else '')
                              + (f' It clicks or fills: {", ".join(used)}.' if used else ''),
                              f'It reads these elements (and properties): {names}.' if names else '') if line]


def launch(org):
    """How a product with a service is started, for whoever writes about it or judges it; None without a service."""
    service = next((r for r in org['deliverables'] if r['type'] == 'service/python-app'), None)
    if service is None:
        return None
    page = next((r['path'] for r in org['deliverables'] if r['type'] == 'web/html-app' and service['id'] in r['depends_on']), '')
    return (f'The factory delivers serve.py, which also ran the steps. The only start: python3 serve.py {service["path"]}{" " + page if page else ""} '
            '(http://127.0.0.1:8000, data in service-data/, Ctrl+C stops it). Write no other server or start command.')


PHOTOGRAPH = frozenset({'godot', 'chromium', 'openscad', 'drawings'})  # the ones that leave pictures of what they open


# How a page asks its own service. Python adds it to the page that depends on one, so no page contains a request of its own.
API = '/* asks the service of this page */'
CLIENT = API + '''
const api = Object.assign(async (method, path, data = {}) => {
  const get = method === 'GET', query = get ? '?' + new URLSearchParams(data ?? {}) : '';
  const reply = await fetch(path + (query.length > 1 ? query : ''), { method, headers: { 'Content-Type': 'application/json', 'X-Account': api.account },
    ...(get ? {} : { body: JSON.stringify(data ?? {}) }) });
  return { status: reply.status, body: await reply.json() };
}, { account: new URLSearchParams(location.search).get('account') || 'demo-a' });'''


# --- checks ----------------------------------------------------------------------------------------------------

def _report(status, reason='', **more):
    return {'status': status, 'reason': reason, 'errors': {}, 'steps': [], 'notes': [], 'pictures': [], 'artifacts': [], **more}


def _pictures(out):
    return sorted(str(p) for p in Path(out).glob('*.png') if p.is_file() and not p.is_symlink() and p.stat().st_size)


def _said(log, nonce, play):
    """The signed report of a probe, only when it answers exactly the declared steps, each one once and in order."""
    lines = [line[len(nonce):] for line in log.splitlines() if line.startswith(nonce)]
    try:
        value = json.loads(lines[0]) if len(lines) == 1 else None
    except ValueError:
        value = None
    if not isinstance(value, dict) or not isinstance(value.get('steps'), list):
        return None
    answered = [s.get('id') for s in value['steps'] if isinstance(s, dict) and type(s.get('passed')) is bool and isinstance(s.get('detail'), str)]
    return value if value.get('problem') or answered == [s['id'] for s in play] and len(answered) == len(value['steps']) else None


_GD_ERROR = re.compile(r'^(?:SCRIPT |USER |SHADER )?ERROR: (?P<text>.+)$')
_GD_PLACE = re.compile(r'res://(?P<file>[A-Za-z0-9_.-]+?)(?:::\w+)?:(?P<line>\d+)')
# What Godot always prints inside the isolation, whatever the project is.
_GD_NOISE = re.compile(r'xdg-user-dir|xkbcommon|Fontconfig|V-Sync|ObjectDB|resources still in use|Leaked instance|audio driver|'
                       r'_factory_|RID allocations|Pages in use|PagedAllocator|text input|input method|XIM', re.I)


def _godot_errors(log, files):
    """file -> messages. An error that names no file of the project belongs to project.godot."""
    out, lines = {}, re.sub(r'\x1b\[[0-9;]*m', '', log).splitlines()
    for n, line in enumerate(lines):
        found = _GD_ERROR.match(line.strip())
        if not found or _GD_NOISE.search(line):
            continue
        near = ' '.join(lines[n:n + 3])
        place = _GD_PLACE.search(near) or re.search(r'res://(?P<file>[A-Za-z0-9_.-]+)', near)
        name = place['file'].rstrip('.') if place and place['file'].rstrip('.') in files else 'project.godot'
        where = f' (line {place["line"]})' if place and 'line' in place.groupdict() and name == place['file'] else ''
        message = f'{found["text"][:220]}{where}'
        if message not in out.setdefault(name, []):
            out[name].append(message)
    return {name: rows[:8] for name, rows in out.items()}


def _write(work, files):
    for name, text in files.items():
        if '/' in name or name.startswith('.'):
            raise ToolError(f'invalid file name {name}')
        (work / name).write_text(text)


def _godot(files, plays, out, probe):
    engine, display = _path('godot'), folder('display')
    if engine is None or display is None:
        return _report('unavailable', 'Godot or its virtual display is not installed (./factory hr tool install godot)')
    nonce, play = secrets.token_hex(16), next(iter(plays.values()), [])
    with tempfile.TemporaryDirectory(prefix='factory-godot-') as scratch:
        work = Path(scratch)
        _write(work, files)
        shutil.copyfile(_PROBES / 'godot_player.gd', work / '_factory_probe.gd')
        (work / '_factory_play.json').write_text(json.dumps(play))
        length = sum(step.get('seconds', 0.5) for step in play)
        program = '/opt/godot/' + ADAPTERS['godot'].release.program
        done = tool_run.run([
            {'name': 'import', 'argv': [program, '--headless', '--path', '/work', '--import'], 'timeout': 120},
            {'name': 'play', 'argv': [program, '--path', '/work', '--rendering-driver', 'opengl3', '--rendering-method', 'gl_compatibility',
                                      '--audio-driver', 'Dummy', '--resolution', '1280x720', '--script', 'res://_factory_probe.gd'], 'stdin': nonce + '\n',
             'timeout': int(60 + 4 * length)}],
            work=work, out=out, binds=[(engine, '/opt/godot')], display=display, writable=True, timeout=int(200 + 4 * length),
            probe=probe or tool_run.run_probe)
    if done['status'] != 'completed':
        return _report('blocked' if done['status'] == 'blocked' else 'failed', done['reason'])
    log = '\n'.join(step['log'] for step in done['steps'])
    said = _said(done['steps'][-1]['log'], nonce, play) if len(done['steps']) == 2 else None
    report = _report('completed', errors=_godot_errors(log, files), steps=said['steps'] if said else [], pictures=_pictures(out),
                     seconds=round(sum(s['seconds'] for s in done['steps']), 1))
    if said is None or said['problem']:
        last = done['steps'][-1]
        report['errors'].setdefault('project.godot', []).append(
            (said or {}).get('problem') or f'the project did not finish its {last["name"]} (exit {last["exit_code"]})')
    elif not report['pictures']:
        report['errors'].setdefault('project.godot', []).append('no picture could be taken, so nothing proves what it shows')
    elif said['blank']:
        report['notes'].append('the first picture is empty: a single flat colour')
        report['errors'].setdefault('project.godot', []).append('the main scene shows nothing on the screen')
    if said and type(said.get('fps')) in (int, float) and said['fps'] > 0:
        report['notes'].append(f'about {said["fps"]:.0f} frames per second while the steps were played, drawn by the processor without a graphics card')
    return report


def service_of(files):
    """The file name of the service among texts by name, or None."""
    return next((name for name, text in files.items() if name.endswith('.py') and re.search(r'^def handle\(', text, re.M)), None)


def _host():
    """The server that is delivered with every service. It is code of the factory: the generated file is only loaded by the
    process that it starts in its own isolation."""
    spec = importlib.util.spec_from_file_location('factory_service_host', _PROBES / 'service_host.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _service(files, plays, out, probe):
    report, host = _report('completed'), _host()
    checked = (probe or tool_run.run_probe)()
    if checked.status != 'observed':
        return _report('blocked', checked.reason)
    for name in [n for n in files if n in plays] or [service_of(files)]:
        play = plays.get(name, [])
        with tempfile.TemporaryDirectory(prefix='factory-service-') as scratch:
            work, data = Path(scratch) / name, Path(scratch) / 'data'
            data.mkdir()
            work.write_text(files[name])
            service = host.Service(work, data)
            try:
                problem = service.start()
                if not problem:
                    rows, problem = host.play(service, play)
                    report['steps'] += [{**row, 'file': name} for row in rows]
            finally:
                service.close()
        if problem or service.errors:
            report['errors'][name] = list(dict.fromkeys([*([problem] if problem else []), *service.errors]))[:8]
        report['notes'].append(f'{name}: started twice on the same data' if any(s.get('restart') for s in play) else f'{name}: started')
    return report


@contextmanager
def _served(files, service, scratch):
    """The service of a page, running in its own isolation with its fictional records. Yields the folder of its socket file and the
    service, which counts what the page asked."""
    if service is None:
        yield None, None
        return
    host, door, data = _host(), scratch / 'door', scratch / 'data'
    scratch.mkdir(exist_ok=True); door.mkdir(); data.mkdir()
    (scratch / service).write_text(files[service])
    running = host.Service(scratch / service, data, demo=True)
    socket = host.listen(running, door)
    try:
        yield door, running
    finally:
        socket.close()
        running.close()


def _web(files, plays, out, probe):
    browser, node = _path('chromium'), sandbox_run.find_node()
    if browser is None or node is None:
        return _report('unavailable', 'Chromium or Node is not installed')
    report = _report('completed')
    service = service_of(files)
    for page in [name for name in files if name.endswith('.html')]:
        mine = service if API in files[page] else None  # only the page that uses the service is opened through it
        nonce, play = secrets.token_hex(16), plays.get(page, [])
        length = sum(step.get('seconds', 0.4) for step in play)
        with tempfile.TemporaryDirectory(prefix='factory-web-') as scratch:
            work, shots = Path(scratch) / 'work', Path(scratch) / 'out'
            work.mkdir(); shots.mkdir()
            _write(work, {name: text for name, text in files.items() if name != service})
            shutil.copyfile(_PROBES / 'web_visitor.mjs', work / '_factory_probe.mjs')
            shutil.copyfile(_PROBES / 'service_host.py', work / '_factory_serve.py')
            (work / '_factory_play.json').write_text(json.dumps(play))
            shutil.copyfile(node, Path(scratch) / 'node'); (Path(scratch) / 'node').chmod(0o755)
            tools = Path(scratch) / 'tools'; tools.mkdir(); (Path(scratch) / 'node').rename(tools / 'node')
            with _served(files, mine, Path(scratch) / 'desk') as (door, desk), _served(files, mine, Path(scratch) / 'phone') as (pocket, _):
                done = tool_run.run([{'name': 'visit', 'argv': ['/opt/node/node', '/work/_factory_probe.mjs', page, nonce, *(['/opt/service/service.sock', '/opt/phone/service.sock'] if mine else [])],
                                      'timeout': int(60 + 6 * length)}], work=work, out=shots,
                                    binds=[(browser, '/opt/chromium'), (tools, '/opt/node'), *([(door, '/opt/service'), (pocket, '/opt/phone')] if mine else [])], timeout=int(85 + 6 * length),
                                    memory=16 << 30, probe=probe or tool_run.run_probe)
            stem = page.removesuffix('.html')
            for picture in _pictures(shots):
                shutil.copyfile(picture, Path(out) / f'{stem}-{Path(picture).name}')
        if done['status'] != 'completed':
            return _report('blocked' if done['status'] == 'blocked' else 'failed', done['reason'])
        said = _said(done['steps'][0]['log'], nonce, play)
        if said is None:
            log = done['steps'][0]['log'].strip()
            if re.search(r'^Node\.js v\d', log, re.M) and '_factory_probe.mjs' in log or 'ERR_ASSERTION' in log:  # our own visitor broke, not the page
                return _report('failed', f'the visitor of the factory stopped, so nothing is known about {page}: {log[-200:]}')
            report['errors'].setdefault(page, []).append(f'the page could not be used: {log[-300:]}')
            continue
        if said['errors']:
            report['errors'].setdefault(page, []).extend(said['errors'])
        if mine and play and not desk.requests:  # it works by itself, so its steps pass and everything is lost at the next visit
            report['errors'].setdefault(page, []).append(f'the page never asked its service {mine} while its steps were played: what it shows and saves has to go through await api(method, path, data)')
        report['steps'] += [{**row, 'file': page} for row in said['steps']]
        good = {row['id'] for row in said['steps'] if row['passed']}
        audit, small = said['audit'] or {}, [row for row in said.get('phone') or [] if row['id'] in good]
        report['notes'] += [f'{page}: {text}' for flag, text in (
            (small, 'the same steps on a phone, from the beginning: these did not pass there, look at its pictures: '
             + '; '.join(f'{row["id"]} ({row["detail"][:120]})' for row in small[:6])),
            (said.get('reloads'), 'the page loaded itself again while it was used, and what was written in it may be lost'),
            (audit.get('overflow'), 'the page is wider than a phone screen'),
            (audit.get('unnamed'), f'{audit.get("unnamed")} controls have no accessible name'),
            (audit.get('images'), f'{audit.get("images")} images have no alternative text')) if flag]
        if audit and not audit.get('overflow'):
            report.setdefault('observed', []).append(f'{page}: used again from the beginning on a phone screen 360 px wide: it does not scroll sideways'
                                                     + (f' and {len(good) - len(small)} of {len(good)} steps passed there' if good else ''))
    report['pictures'] = _pictures(out)
    return report


def _drawings(files, plays, out, probe):
    """A picture of every drawing, so that whoever judges a plan or a logo sees it and does not have to imagine it from its code."""
    def look(name):
        sheet = ('<!doctype html><html lang="en"><meta name="viewport" content="width=device-width"><title>Drawing</title>'
                 '<style>body{margin:0;background:#fff}img{display:block;width:100vw;height:100vh;object-fit:contain}</style>'
                 f'<img src="{name}" alt="Drawing">')
        with tempfile.TemporaryDirectory(prefix='factory-drawing-') as folder:
            seen = _web({'sheet.html': sheet, name: files[name]}, {}, folder, probe)
            for path in seen['pictures']:
                if path.endswith('-00-start.png'):
                    shutil.copyfile(path, Path(out) / f'{name.removesuffix(".svg")}.png')
        return name, seen
    report = _report('completed')
    with ThreadPoolExecutor(4) as pool:
        for name, seen in pool.map(look, [name for name in files if name.endswith('.svg')]):
            if seen['status'] != 'completed':
                return seen
            if seen['errors']:
                report['errors'][name] = [row for rows in seen['errors'].values() for row in rows]
    report['pictures'] = _pictures(out)
    return report


def _stl_size(raw):
    """(width, depth, height, triangles) of an ASCII or binary STL."""
    if raw[:5] == b'solid' and b'facet' in raw[:400]:
        points = [tuple(map(float, m)) for m in re.findall(rb'vertex\s+(\S+)\s+(\S+)\s+(\S+)', raw)]
    else:
        count, = struct.unpack_from('<I', raw, 80)
        points = [struct.unpack_from('<3f', raw, 84 + 50 * n + 12 * v) for n in range(count) for v in (1, 2, 3)]
    if not points:
        return None
    return (*(round(max(p[a] for p in points) - min(p[a] for p in points), 4) for a in range(3)), len(points) // 3)


def _openscad(files, plays, out, probe):
    program, display = folder('openscad'), folder('display')
    if program is None or display is None:
        return _report('unavailable', 'OpenSCAD or its virtual display is not installed (./factory hr tool install openscad)')
    report = _report('completed')
    with tempfile.TemporaryDirectory(prefix='factory-cad-') as scratch:
        work = Path(scratch)
        _write(work, {name: text for name, text in files.items() if name.endswith('.scad')})
        for name in [n for n in files if n.endswith('.scad')]:
            stem = name.removesuffix('.scad')
            tool = '/opt/openscad/usr/bin/openscad'
            done = tool_run.run([
                {'name': 'solid', 'argv': [tool, '-o', f'/out/{stem}.stl', f'/work/{name}'], 'timeout': 150},
                {'name': 'picture', 'argv': [tool, '-o', f'/out/{stem}.png', '--imgsize=1000,750', '--viewall', '--autocenter',
                                             '--projection=p', f'/work/{name}'], 'timeout': 60, 'required': False}],
                work=work, out=out, binds=[(program, '/opt/openscad')], display=display, timeout=240, memory=16 << 30,
                env={'LD_LIBRARY_PATH': '/opt/openscad/usr/lib:/opt/display/usr/lib/x86_64-linux-gnu'}, probe=probe or tool_run.run_probe)
            if done['status'] != 'completed':
                return _report('blocked' if done['status'] == 'blocked' else 'failed', done['reason'])
            first, solid = done['steps'][0], Path(out) / f'{stem}.stl'
            # A model may place its own camera ($vpr, $vpt, $vpd); the program only notes that ours is not used.
            wrong = [line.strip()[:200] for line in first['log'].splitlines() if re.match(r'\s*(?:ERROR|WARNING)', line) and 'in favor of $vp' not in line]
            size = _stl_size(solid.read_bytes()) if first['exit_code'] == 0 and solid.is_file() and not solid.is_symlink() else None
            if size is None or wrong:
                report['errors'][name] = wrong[:8] or [f'no solid was produced (exit {first["exit_code"]})']
                continue
            simple = re.search(r'Simple:\s+(\w+)', first['log'])
            if simple and simple[1] != 'yes':
                report['errors'].setdefault(name, []).append('the solid is not a closed manifold')
            report['artifacts'].append({'file': solid.name, 'made_by': 'openscad', 'size_mm': list(size[:3]), 'triangles': size[3],
                                        'sha256': sha256(solid.read_bytes()).hexdigest()})
            wanted = plays.get(name) or {}
            for axis, real in zip('xyz', size):
                if axis in wanted:
                    report['steps'].append({'id': f'size-{axis}', 'file': name, 'passed': abs(real - wanted[axis]) <= wanted.get('tolerance', 0.2),
                                            'detail': f'{axis} measures {real} mm (expected {wanted[axis]} mm)'})
    report['pictures'] = _pictures(out)
    return report


# Every game contains the engine, whose licences ask for their text in each copy. The engine itself knows its own.
_GODOT_LICENCES = '''extends SceneTree

func _init() -> void:
	var out := PackedStringArray(["This program contains Godot Engine " + Engine.get_version_info()["string"], "", Engine.get_license_text(), "", "Third-party components", ""])
	for part in Engine.get_copyright_info():
		out.append(part["name"])
		for piece in part["parts"]:
			for owner in piece["copyright"]:
				out.append("  Copyright (c) " + owner)
			out.append("  Licence: " + piece["license"])
	for name in Engine.get_license_info():
		out.append_array(["", "=== " + name, "", Engine.get_license_info()[name]])
	var file := FileAccess.open("/out/GODOT-LICENSES.txt", FileAccess.WRITE)
	file.store_string("\\n".join(out))
	file.close()
	quit()
'''


def _godot_export(files, target, out, *, probe=None):
    """A native program of a generated project, built with the official export templates. It is never started on the host."""
    names = {'windows': ('Windows Desktop', 'game.exe'), 'linux': ('Linux', 'game.x86_64')}
    if target not in names:
        raise ToolError(f'this adapter exports to {", ".join(names)}')
    engine, templates = _path('godot'), folder('godot-templates')
    if engine is None or templates is None:
        return _report('unavailable', 'the official export templates are not installed (./factory hr tool install godot-templates)')
    platform, name = names[target]
    preset = (f'[preset.0]\n\nname="{platform}"\nplatform="{platform}"\nrunnable=true\nexport_filter="all_resources"\ninclude_filter=""\n'
              f'exclude_filter="_factory_*"\nexport_path=""\n\n[preset.0.options]\n\nbinary_format/embed_pck=true\n'
              'binary_format/architecture="x86_64"\n')
    with tempfile.TemporaryDirectory(prefix='factory-export-') as scratch:
        work = Path(scratch)
        _write(work, files)
        (work / 'export_presets.cfg').write_text(preset)
        program, steps = '/opt/godot/' + ADAPTERS['godot'].release.program, []
        steps.append({'name': 'export', 'argv': [program, '--headless', '--path', '/work', '--export-release', platform, f'/out/{name}'], 'timeout': 200})
        (work / '_factory_licences.gd').write_text(_GODOT_LICENCES)
        steps.append({'name': 'licences', 'argv': [program, '--headless', '--path', '/work', '--script', 'res://_factory_licences.gd'], 'timeout': 60})
        done = tool_run.run(steps, work=work, out=out, writable=True, timeout=300, probe=probe or tool_run.run_probe,
                            binds=[(engine, '/opt/godot'), (templates, '/opt/templates')], env={'XDG_DATA_HOME': '/opt/templates/data'})
    if done['status'] != 'completed':
        return _report('failed', done['reason'])
    made, failed = Path(out) / name, next((s for s in done['steps'] if s['exit_code'] != 0), None)
    if not failed and made.is_file() and not made.is_symlink() and target == 'linux':
        with tempfile.TemporaryDirectory(prefix='factory-start-') as empty:  # it opens and closes, and cannot touch its own file
            done = tool_run.run([{'name': 'start', 'argv': [f'/work/{name}', '--headless', '--quit-after', '120'], 'timeout': 60}],
                                work=out, out=empty, timeout=90, probe=probe or tool_run.run_probe)
        failed = None if done['status'] == 'completed' and done['steps'][0]['exit_code'] == 0 else (done['steps'] or [{'name': 'start', 'log': done.get('reason', '')}])[0]
    if failed or not made.is_file() or made.is_symlink():
        return _report('failed', f'{(failed or done["steps"][-1])["name"]}: {(failed or done["steps"][-1])["log"].strip()[-300:]}')
    raw = made.read_bytes()
    if raw[:2] != b'MZ' and raw[:4] != b'\x7fELF':
        return _report('failed', 'the export is not a native program')
    notices = Path(out) / 'GODOT-LICENSES.txt'
    if not notices.is_file() or notices.is_symlink() or 'MIT' not in notices.read_text(errors='replace')[:20_000]:
        return _report('failed', 'the licences of the engine could not be written next to the program')
    return _report('completed', notes=['ship GODOT-LICENSES.txt with every copy of the program'], artifacts=[{'file': name, 'made_by': 'godot', 'target': target, 'bytes': len(raw),
                                            'sha256': sha256(raw).hexdigest(), 'started': target == 'linux'}])


def for_type(kind):
    """The adapter that opens this deliverable type, or None."""
    return next((a for a in ADAPTERS.values() if kind in a.types), None)


def examine(tool, files, plays, out, *, probe=None):
    """Open, run and measure generated files with one tool. `files` maps names to texts, `plays` names to declared steps.
    A report never upgrades anything by itself: it lists errors per file, passed steps, notes and pictures."""
    adapter = get(tool)
    if adapter.check is None:
        return _report('unavailable', f'{adapter.name} has no check in the factory yet')
    out = Path(out)
    out.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        return {'tool': tool, 'version': status(tool)['found'][0]['version'], **adapter.check(files, plays, out, probe)}
    except (OSError, subprocess.SubprocessError, ValueError) as error:
        return {'tool': tool, 'version': None, **_report('failed', f'{type(error).__name__}: {error}'[:300])}


# --- the registry ----------------------------------------------------------------------------------------------

_GODOT = '4.8-stable'
_GODOT_URL = f'https://github.com/godotengine/godot/releases/download/{_GODOT}/'
register(Adapter('display', 'Virtual display (Xvfb)', 'support', (), 'MIT', 'https://www.x.org', _own('display'), release=Release(
    'ubuntu-1', 2_000_000, kind='apt', program='usr/bin/Xvfb',
    packages=('xvfb', 'libxfont2', 'libunwind8', 'libxcvt0', 'x11-xkb-utils', 'xkb-data', 'libfontenc1', 'libxkbfile1'))))
register(Adapter(
    'godot', 'Godot Engine 4', 'game engine', ('windows', 'linux', 'macos', 'web', 'android'), 'MIT', 'https://godotengine.org',
    _own('godot', lambda: _folders('Program Files (x86)/Steam/steamapps/common/Godot Engine')), needs=('display',),
    release=Release('4.8', 66_987_858, f'{_GODOT_URL}Godot_v{_GODOT}_linux.x86_64.zip',
                    'df6cc1aa1dab73ae61bfe9607a4cbcd8e9d8312f1c2792bc7234c2c3bb3b8893', program=f'Godot_v{_GODOT}_linux.x86_64'),
    types=('godot/project', 'godot/scene', 'godot/script', 'godot/shader'), check=_godot, export=_godot_export))
register(Adapter(
    'godot-templates', 'Godot export templates', 'support', ('windows', 'linux'), 'MIT', 'https://godotengine.org', _own('godot-templates'),
    release=Release('4.8', 1_351_038_273, f'{_GODOT_URL}Godot_v{_GODOT}_export_templates.tpz',
                    'b8469c093e25fab3b78c8e3e12474cd962550116ba363eac7bb83adc9c730c78', keep=tuple(
                        (f'templates/{name}', f'data/godot/export_templates/4.8.stable/{name}')
                        for name in ('version.txt', 'windows_release_x86_64.exe', 'windows_release_x86_64_console.exe', 'linux_release.x86_64')))))
register(Adapter('chromium', 'Chromium (headless)', 'browser', ('web',), 'BSD-3-Clause', 'https://www.chromium.org', _chromium,
                 needs=('node',), types=('web/html-app',), check=_web))
register(Adapter('drawings', 'Chromium (drawings)', 'support', (), 'BSD-3-Clause', 'https://www.chromium.org', _chromium, needs=('node',),
                 types=('image/svg',), check=_drawings))
register(Adapter(
    'openscad', 'OpenSCAD', 'parametric CAD', ('3d-print', 'stl'), 'GPL-2.0 (the tool, not the models)', 'https://openscad.org',
    _own('openscad', lambda: _folders('Program Files/OpenSCAD')), needs=('display',),
    release=Release('2021.01', 40_759_336, 'https://files.openscad.org/OpenSCAD-2021.01-x86_64.AppImage',
                    'f758528f2cd213f773c7a105fb63bf3b45bf754b0f586fbb7c9cd653ffcd0882', kind='appimage', program='usr/bin/openscad'),
    types=('cad/openscad',), check=_openscad))
register(Adapter(
    'blender', 'Blender', '3D modelling and rendering', ('3d-model', 'animation', 'render'), 'GPL-3.0 (the tool, not the models)',
    'https://www.blender.org', _own('blender', lambda: _folders('Program Files/Blender Foundation/*')),
    release=Release('5.3.1', 405_880_728, 'https://download.blender.org/release/Blender5.3/blender-5.3.1-linux-x64.tar.xz',
                    '32949925325bb85ee4273ea4c05841aa7abad81c5549c1543409f6824bc182fe', kind='tar', program='blender')))
register(Adapter('unity', 'Unity', 'game engine', ('windows', 'consoles', 'android', 'ios', 'web'), 'proprietary, revenue limits',
                 'https://unity.com', _unity, cost='free up to the revenue limit of its licence',
                 terms='it needs a Unity account and the acceptance of its licence by the founder'))
register(Adapter('unreal', 'Unreal Engine', 'game engine', ('windows', 'consoles'), 'proprietary, royalties', 'https://www.unrealengine.com',
                 lambda: _folders('Program Files/Epic Games/UE_*') or [_row('windows', ABSENT)], cost='royalties above a revenue limit',
                 terms='it needs an Epic account and the acceptance of its licence by the founder'))
register(Adapter('dotnet', '.NET SDK', 'desktop and services', ('windows', 'linux', 'macos'), 'MIT', 'https://dotnet.microsoft.com',
                 lambda: _folders('Program Files/dotnet/sdk/*') + [r for r in _command(('dotnet',))() if r['state'] != ABSENT] or [_row('windows', ABSENT)]))
register(Adapter('visual-studio', 'Visual Studio', 'desktop development', ('windows',), 'proprietary (Community: conditions)',
                 'https://visualstudio.microsoft.com', lambda: _folders('Program Files/Microsoft Visual Studio/20*/*', version=r'(20\d\d)') or [_row('windows', ABSENT)],
                 cost='Community is free under conditions', terms='its licence conditions are accepted by the founder'))
register(Adapter('android-studio', 'Android Studio', 'mobile development', ('android',), 'Apache-2.0 (SDK: own terms)',
                 'https://developer.android.com/studio', lambda: _folders('Program Files/Android/Android Studio*') or [_row('windows', ABSENT)],
                 terms='the Android SDK licence is accepted by the founder'))
register(Adapter('freecad', 'FreeCAD', 'mechanical CAD and BIM', ('step', 'ifc', 'dxf'), 'LGPL-2.1', 'https://www.freecad.org',
                 lambda: _folders('Program Files/FreeCAD*') + [r for r in _command(('freecadcmd', 'FreeCADCmd'))() if r['state'] != ABSENT] or [_row('linux', ABSENT)]))
register(Adapter('node', 'Node.js', 'runtime', ('web', 'server'), 'MIT', 'https://nodejs.org', _node,
                 types=('code/js-module', 'code/js-tests')))
register(Adapter('python', 'Python', 'runtime', ('server', 'automation'), 'PSF-2.0', 'https://www.python.org', _command(('python3',)),
                 types=('code/python-module', 'code/python-tests')))
register(Adapter('python-service', 'Python service with SQLite', 'server', ('server', 'web'), 'PSF-2.0', 'https://www.python.org', _command(('python3',)),
                 types=('service/python-app',), check=_service))
register(Adapter('ffmpeg', 'FFmpeg', 'audio and video', ('video', 'audio'), 'LGPL/GPL', 'https://ffmpeg.org', _command(('ffmpeg',), ('-version',))))
