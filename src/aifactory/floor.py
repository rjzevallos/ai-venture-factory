"""3D office of one project (Agent Floor) as a read-only observer.

The runner and the session hooks append sanitised events to <project>/floor/events.jsonl; a separate process
(tools/floor/office.mjs) shows them. Nothing here can change, delay for long or stop the work: recording never
raises, and a closed office loses nothing but the view. Texts are ids, titles and fixed words.
"""

from hashlib import sha256
import json
import os
from pathlib import Path
import re
import secrets
import select
import shutil
import signal
import subprocess
import time

from . import settings
from .authorization import contains_secret
from .checkpoints import _encode, _locked_directory, _private, _replace_private_record

OFFICE = settings.DATA / 'tools' / 'floor' / 'office.mjs'
UPSTREAM = settings.OFFICE  # built from its own repository by scripts/install_components.sh
# Server code of develop212/agent-floor at commit c5422bbea7d6d7c814dd8ef60737ccaebef8e6e8 (MIT).
PINNED = {'server/index.mjs': '98c33db1d6c8fd98aa2d4ec97e27ec52ba6483a90f1954413c3ab11940886e1a',
          'shared/protocol.js': '5d7de3644cd009b41a16c7e7e63b1d5ded20a75fbdfaab3fcc3f293ced69c53b'}

SPOOL = 'events.jsonl'
DIRECTOR = 'director'
_ID = re.compile(r'(?!constructor\Z)[a-z][a-z0-9-]{0,47}\Z')  # upstream keeps agents in plain JS objects
_TYPES = frozenset({'join', 'status', 'tool', 'message', 'task', 'leave'})  # never 'reset'
_STATUSES = frozenset({'idle', 'thinking', 'working', 'waiting', 'done', 'error'})
_CAPS = {'name': 40, 'role': 40, 'source': 32, 'activity': 120, 'tool': 40, 'text': 120, 'task': 120}
_OPAQUE = re.compile(r'[A-Za-z0-9_+/=]{32,}')  # keys and digests, never a word of a title
_LIMIT = 256 * 1024
_WAIT = 0.5  # a session can hold the lock of its own folder: drop the event rather than the work
_SKEW = 1000

_DIRECTOR = {'role': 'Lead', 'team': {'id': 'direction', 'name': 'Direction'}}
_HOOKS = {'SessionStart': ('idle', 'Session opened'), 'UserPromptSubmit': ('thinking', 'Reading a request'),
          'PostToolUse': ('thinking', 'Thinking'), 'Notification': ('waiting', 'Waiting for the founder'),
          'PermissionRequest': ('waiting', 'Waiting for the founder'), 'Stop': ('idle', 'Ready'),
          'SessionEnd': ('idle', 'Session closed')}
_TOOLS = {**{name: name for name in ('Read', 'Edit', 'Write', 'Glob', 'Grep', 'Bash', 'Skill')},
          'NotebookEdit': 'Edit', 'WebSearch': 'Web', 'WebFetch': 'Web', 'Task': 'Agent', 'Agent': 'Agent',
          'AskUserQuestion': 'Question', 'mcp__ai-venture-factory__run_workflow': 'Workflow',
          'mcp__ai-venture-factory__company_skills': 'Skills', 'mcp__ai-venture-factory__company_hr': 'HR', 'mcp__exa__web_search_exa': 'Web',
          'mcp__exa__web_fetch_exa': 'Web'}


class FloorError(ValueError):
    pass


# ---------------------------------------------------------------- recording

def _text(value, cap):
    if not isinstance(value, str) or contains_secret(value) or _OPAQUE.search(value):
        return ''
    kept = ''.join(c if c.isalnum() or c in '.,:;()/+#%_-' else ' ' for c in value[:cap * 4])
    return ' '.join(kept.split())[:cap].rstrip()


def _event(type, agent, fields):
    """The only shape that reaches the spool; None when unusable. `parent` is not accepted: upstream removes
    finished agents that have one, and employees stay at their desks."""
    if type not in _TYPES or not isinstance(agent, str) or not _ID.fullmatch(agent):
        return None
    event = {'type': type, 'agent': agent}
    for key, cap in _CAPS.items():
        text = _text(fields.get(key), cap)
        if text:
            event[key] = text
    if fields.get('status') in _STATUSES:
        event['status'] = fields['status']
    team = fields.get('team')
    if isinstance(team, dict) and isinstance(team.get('id'), str) and _ID.fullmatch(team['id']):
        event['team'] = {'id': team['id'], 'name': _text(team.get('name'), 40) or team['id']}
    if type == 'message':
        to = fields.get('to')
        to = [to] if isinstance(to, str) else to if isinstance(to, list) else []
        event['to'] = [x for x in to if isinstance(x, str) and _ID.fullmatch(x) and x != agent][:16]
        if not event['to']:
            return None
    return event


def _parse(data):
    """Valid events of the spool; the project's own session can write anything in it."""
    out = []
    for line in data.split(b'\n'):
        try:
            raw = json.loads(line)
            event = _event(raw['type'], raw['agent'], raw)
            if event and type(raw['ts']) is int:
                out.append({**event, 'ts': raw['ts']})
        except (ValueError, TypeError, KeyError, RecursionError):
            continue
    return out


def _compact(data):
    """Keep who is here (last join, status and task of everyone who has not left) and the newest events."""
    events = _parse(data)
    lines = [_encode(event) + b'\n' for event in events]
    roster = {}
    for index, event in enumerate(events):
        if event['type'] == 'leave':
            roster = {key: at for key, at in roster.items() if key[0] != event['agent']}
        elif event['type'] in ('join', 'status', 'task'):
            roster[event['agent'], event['type']] = index
    keep = set()
    for order, room in ((sorted(roster.values(), reverse=True), _LIMIT // 4), (range(len(lines) - 1, -1, -1), _LIMIT // 4)):
        for index in order:
            room -= len(lines[index])
            if room < 0:
                break
            keep.add(index)
    return b''.join(lines[index] for index in sorted(keep))


def _write(folder, make):
    fd = os.open(SPOOL, os.O_RDWR | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600, dir_fd=folder)
    try:
        info = os.fstat(fd)
        if not _private(info):
            return
        data = os.pread(fd, 2 * _LIMIT, max(0, info.st_size - 2 * _LIMIT))
        events = [event for event in make(data) if event]
        if not events:
            return
        # Strictly increasing times let a reader skip what a compacted file repeats; a wrong clock is not inherited.
        now, last = time.time_ns() // 1_000_000, next((e['ts'] for e in reversed(_parse(data[-8192:]))), 0)
        stamp = last + 1 if now <= last <= now + _SKEW else now
        lines = b''.join(_encode({**event, 'ts': stamp + n}) + b'\n' for n, event in enumerate(events))
        if info.st_size + len(lines) > _LIMIT:
            _replace_private_record(folder, SPOOL, _compact(data) + lines)
        else:  # a writer killed mid-line must not swallow the next event
            os.write(fd, (b'\n' if data and not data.endswith(b'\n') else b'') + lines)
    finally:
        os.close(fd)


def _record(ws, make):
    try:
        root = Path(ws.root)
        if not (root / 'project.json').is_file():
            return
        deadline = time.monotonic() + _WAIT
        while True:
            try:
                with _locked_directory(root / 'floor', exclusive=True, create=True, blocking=False) as folder:
                    return _write(folder, make)
            except BlockingIOError:
                if time.monotonic() > deadline:
                    return
                time.sleep(0.01)
    except Exception:  # an observer: losing the event is always better than losing the work
        return


def emit(ws, type, agent, **fields):
    """Append one sanitised protocol event; no-op outside a project and never raises."""
    _record(ws, lambda data: [_event(type, agent, fields)])


def _word(value, fallback):
    return value if isinstance(value, str) and re.fullmatch(r'[a-z][a-z0-9_-]{0,39}', value) else fallback


def roster(ws, employees, departments, profile):
    """Everyone hired is at a desk in the room of their department. Repeating it only records the differences."""
    def make(data):
        present = {}
        for event in _parse(data):
            if event['type'] == 'join':
                present[event['agent']] = {k: v for k, v in event.items() if k != 'ts'}
            elif event['type'] == 'leave':
                present.pop(event['agent'], None)
        source = _word(profile, 'factory')
        joins = [_event('join', DIRECTOR, {**_DIRECTOR, 'name': 'Director', 'source': source})]
        for person in employees:
            room = departments.get(person.get('department'))
            if room is None or person.get('status', 'active') != 'active':
                continue
            joins.append(_event('join', person['id'], {
                'role': 'Lead' if room.get('head') == person['id'] else person.get('title'), 'source': source,
                'name': person.get('title') if room.get('head') == person['id'] else None,
                'team': {'id': person['department'], 'name': room.get('name') or person['department']}}))
        joins = [event for event in joins if event]
        staff = {event['agent'] for event in joins}
        return ([_event('leave', agent, {}) for agent in present if agent not in staff]
                + [event for event in joins if present.get(event['agent']) != event])
    _record(ws, make)


def _working(task_id):
    return f'Working on {_word(task_id, "a task")}'


def task_started(ws, employee, task_id, title, producers=()):
    """`producers` are the employees whose accepted work this task really consumes: each hands it over now."""
    def make(data):
        handed = _word(task_id, 'a task')
        givers = [p for p in dict.fromkeys(producers) if p != employee]
        return [*(_event('message', p, {'to': [employee], 'text': f'Accepted work for {handed}'}) for p in givers),
                _event('status', employee, {'status': 'working', 'activity': f'{_working(task_id)}: {_text(title, 80)}'}),
                _event('task', employee, {'task': _text(title, 80) or handed})]
    _record(ws, make)


def task_accepted(ws, employee, task_id, repaired=False):
    emit(ws, 'status', employee, status='done',
         activity=f'Accepted {_word(task_id, "a task")}{" after one repair" if repaired else ""}')


def work_accepted(ws, employee):
    emit(ws, 'status', employee, status='done', activity='Files accepted')


def task_rejected(ws, employee, task_id):
    emit(ws, 'status', employee, status='error', activity=f'Checks rejected {_word(task_id, "a task")}')


def task_blocked(ws, employee, task_id, reason):
    emit(ws, 'status', employee, status='error',
         activity=f'Blocked {_word(task_id, "a task")}: {_word(reason, "see the receipts")}')


def paused(ws, task_id, profile, reason):
    """Whoever was on that task waits too; the receipts, not the office, decide how it continues."""
    def make(data):
        doing = {event['agent']: event.get('activity', '') for event in _parse(data) if event['type'] == 'status'}
        words = f'Paused at {_word(task_id, "a task")}: {_word(reason, "see the receipts")} ({_word(profile, "profile")})'
        waiting = [agent for agent, activity in doing.items()
                   if activity == _working(task_id) or activity.startswith(_working(task_id) + ':')]
        return [*(_event('status', agent, {'status': 'waiting', 'activity': words}) for agent in waiting),
                _event('status', DIRECTOR, {**_DIRECTOR, 'status': 'waiting', 'activity': words})]
    _record(ws, make)


# What Human Resources really does, in fixed words; the detail is an id, a competency or a public repository name.
_HR = {'hire': ('working', 'Selecting'), 'search': ('working', 'Searching skills for'), 'read': ('thinking', 'Reading a skill of'),
       'train': ('working', 'Training in'), 'trained': ('idle', 'Training done'), 'trial': ('working', 'Making the sample'),
       'evaluate': ('thinking', 'Evaluating the sample'), 'evaluated': ('done', 'Evaluated'), 'fit': ('done', 'Accepted: fit for the job'),
       'needs-review': ('waiting', 'Sample not accepted yet'), 'compare': ('thinking', 'Comparing platforms for'),
       'install': ('working', 'Installing'), 'searched': ('idle', 'Search finished for'), 'compared': ('done', 'Recommendation ready for'),
       'installed': ('idle', 'Installed'), 'hired': ('idle', 'Hired')}


def hr_event(ws, agent, kind, word=''):
    if kind in _HR:
        status, text = _HR[kind]
        emit(ws, 'status', agent, status=status, activity=f'{text} {_text(word, 60)}'.strip())


def director(ws, status, word):
    emit(ws, 'status', DIRECTOR, **_DIRECTOR, status=status, activity=_text(word, 60))


def session_event(ws, name, tool=None):
    """One Claude Code hook: only its event name and the tool name, both mapped to fixed words."""
    if name == 'PreToolUse':
        known = _TOOLS.get(tool, 'Tool') if isinstance(tool, str) else 'Tool'
        emit(ws, 'tool', DIRECTOR, **_DIRECTOR, tool=known, activity=f'Using {known}')
    elif isinstance(name, str) and name in _HOOKS:
        director(ws, *_HOOKS[name])


# ---------------------------------------------------------------- office process (founder side)

def _founder(project):
    from . import projects
    return _locked_directory(Path(projects.founder_dir(project.workspace())) / 'offices', exclusive=True, create=True)


def _read_private(folder, name):
    try:
        fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=folder)
    except FileNotFoundError:
        return None
    try:
        return os.read(fd, 4096) if _private(os.fstat(fd)) else None
    finally:
        os.close(fd)


def _load(folder, project):
    try:
        state = json.loads(_read_private(folder, f'{project.id}.json') or b'null')
        token = (_read_private(folder, f'{project.id}.token') or b'').decode('ascii').strip()
    except ValueError:
        return None
    if (not isinstance(state, dict) or any(type(state.get(k)) is not int for k in ('pid', 'started', 'port'))
            or state['pid'] <= 1 or not 0 < state['port'] < 65536 or not re.fullmatch(r'[0-9a-f]{32}|[0-9a-f]{64}', token)):  # 64: offices opened before 0.1.0-alpha.1
        return None
    return {**state, 'token': token}


def _started(pid):
    return int(Path(f'/proc/{pid}/stat').read_text().rpartition(')')[2].split()[19])


def _process(project, state):
    """A pidfd of this project's office, or None. The number alone may belong to another process by now."""
    if state is None:
        return None
    try:
        handle = os.pidfd_open(state['pid'])
    except OSError:
        return None
    try:
        argv = Path(f'/proc/{state["pid"]}/cmdline').read_bytes().split(b'\0')
        if (_started(state['pid']) == state['started'] and os.fsencode(OFFICE) in argv
                and os.fsencode(project.root / 'floor' / SPOOL) in argv):
            return handle
    except (OSError, ValueError, IndexError):
        pass
    os.close(handle)
    return None


def _check_upstream(upstream):
    for name, digest in PINNED.items():
        try:
            found = sha256((upstream / name).read_bytes()).hexdigest()
        except OSError:
            raise FloorError('Agent Floor is not installed: run aifactory setup') from None
        if found != digest:
            raise FloorError(f'Agent Floor is not the reviewed revision: {name}')
    if not (upstream / 'dist' / 'index.html').is_file():
        raise FloorError('the Agent Floor web interface is not built: run aifactory setup')
    try:  # the installer's manifest: every served file is the one built from the pinned commit
        listed = json.loads((upstream / 'component.json').read_text())['files']
        found = {str(p.relative_to(upstream)): sha256(p.read_bytes()).hexdigest()
                 for p in upstream.rglob('*') if p.is_file() and p.name != 'component.json'}
    except (OSError, ValueError, KeyError, TypeError):
        raise FloorError('Agent Floor has no valid manifest: run aifactory setup') from None
    if found != listed:
        raise FloorError('Agent Floor files differ from their manifest: run aifactory setup')


def _url(state):
    return f'http://127.0.0.1:{state["port"]}/?key={state["token"]}'


def _port(process, seconds=10):
    """The one line the office prints; anything else means it did not start."""
    if select.select([process.stdout], [], [], seconds)[0]:
        try:
            port = json.loads(os.read(process.stdout.fileno(), 200)).get('port')
        except (ValueError, AttributeError):
            port = None
        if type(port) is int and 0 < port < 65536:
            return port
    process.kill()
    process.wait()
    raise FloorError('the office did not start')


def _seat(project):
    """Projects that keep the base team never propose an organisation: seat whoever their own registry employs."""
    try:
        from . import company, profiles
        ws = project.workspace()
        data = company.load_for(ws)
        roster(ws, data['employees'], data['departments'], profiles.active(ws))
    except Exception:  # an office without a roster is still a valid office
        pass


def open_office(project, *, upstream=None):
    """Start (or find) the office of one project and return its private address, key included."""
    upstream = Path(upstream or UPSTREAM).resolve()
    with _founder(project) as folder:
        state = _load(folder, project)
        handle = _process(project, state)
        if handle is not None:
            os.close(handle)
            return _url(state)
        _check_upstream(upstream)
        node = shutil.which('node')
        if node is None:
            raise FloorError('node is not installed')
        spool = project.root / 'floor' / SPOOL
        try:
            with _locked_directory(spool.parent, exclusive=False, create=True, blocking=False):
                pass
        except BlockingIOError:
            pass  # a writer is using it, so it exists and is private
        _seat(project)
        token = secrets.token_hex(16)  # the whole address fits in one line of a terminal, so it can be copied
        _replace_private_record(folder, f'{project.id}.token', token.encode())
        from . import projects
        token_file = Path(projects.founder_dir(project.workspace())) / 'offices' / f'{project.id}.token'
        # Node's own permission model: this process can read these paths, write none and start nothing.
        readable = (OFFICE, f'{upstream}/', f'{spool.parent}/', token_file)
        process = subprocess.Popen(
            [node, '--permission', *(f'--allow-fs-read={path}' for path in readable), str(OFFICE),
             '--upstream', str(upstream), '--spool', str(spool), '--token-file', str(token_file)],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, cwd='/',
            env={'PATH': '/usr/bin:/bin', 'LANG': 'C.UTF-8', 'OFFICE_NAME': _text(project.meta.get('label'), 60)}, start_new_session=True)
        with process.stdout:
            port = _port(process)
        state = {'pid': process.pid, 'started': _started(process.pid), 'port': port}
        _replace_private_record(folder, f'{project.id}.json', _encode(state))
        return _url({**state, 'token': token})


def said(project, url, *, idea=False, sample=''):
    """What the founder reads first: that the team works on the idea, and where to watch this company. In their language."""
    from . import words
    if url:
        lines = ['Watch your company in 3D: copy this address into your browser.', '', url]
    elif (UPSTREAM / 'dist' / 'index.html').is_file():
        lines = ['To watch your company in 3D, run this in another terminal:', '', f'aifactory office {project.id}']
    else:
        lines = ['To watch your company in 3D, run this in another terminal:', '', f'aifactory setup && aifactory office {project.id}']
    table = words.LANGUAGES.get(words.code(sample=f'{sample} {project.meta.get("idea") or ""}'), ({},))[0]
    return '\n'.join(table.get(line, line) for line in (['Your team is already working on your idea.'] if idea else []) + lines) + '\n'


_IDEA = 20  # characters: what `venture new` asks of an idea


def _brings_idea(project, text):
    """A guess, only for the words of a message: the project has no venture yet, and this is neither a short word, a question nor another command."""
    from . import venture
    return (len(text) >= _IDEA and (text[0] != '/' or text.startswith('/venture ')) and not text.endswith('?')
            and not venture.listing(project.workspace()))


def note(project, session, prompt):
    """The message of one session for its founder, or None when they already have it: the address with their first words and
    whenever it changes, and that the work has started with the ones that bring the idea."""
    text = prompt.strip() if isinstance(prompt, str) else ''
    idea = _brings_idea(project, text)
    name, session = f'{project.id}.told', sha256(str(session).encode()).hexdigest()[:16]
    with _founder(project) as folder:
        rows = [row.split() for row in (_read_private(folder, name) or b'').decode('ascii', 'replace').splitlines()]
        told = {row[0]: (row[1], row[2]) for row in rows if len(row) == 3}  # session: what it was told, and of which office
        kind, office = told.pop(session, ('', ''))
        state = _load(folder, project)
        handle = _process(project, state)
        if handle is not None:
            os.close(handle)
        url = _url(state) if handle is not None else None
        now = sha256(url.encode()).hexdigest()[:16] if url else '-'
        idea = idea and kind != 'idea'
        if kind and not idea and (now == office or not url):  # an office that the founder closed is not announced
            return None
        told[session] = ('idea' if idea or kind == 'idea' else 'address', now)
        _replace_private_record(folder, name, ''.join(f'{s} {k} {o}\n' for s, (k, o) in list(told.items())[-20:]).encode())
    return said(project, url, idea=idea, sample=text)


def close_office(project):
    """Stop this project's office; True when it was running. Only a verified office process is signalled."""
    with _founder(project) as folder:
        handle = _process(project, _load(folder, project))
        if handle is not None:
            try:
                for sign in (signal.SIGTERM, signal.SIGKILL):
                    signal.pidfd_send_signal(handle, sign)
                    if select.select([handle], [], [], 3)[0]:
                        break
            except ProcessLookupError:
                pass
            finally:
                os.close(handle)
        for name in (f'{project.id}.json', f'{project.id}.token'):
            try:
                os.unlink(name, dir_fd=folder)
            except FileNotFoundError:
                pass
        return handle is not None


def offices(master=None):
    """Offices opened by the founder, one per project; keys are never listed."""
    from . import projects
    out = []
    for row in projects.listing(master):
        project = projects.open_project(row['id'], master)
        with _founder(project) as folder:
            state = _load(folder, project)
            handle = _process(project, state)
        if handle is not None:
            os.close(handle)
        if state is not None:
            out.append({'project': project.id, 'label': row.get('label') or '', 'port': state['port'],
                        'running': handle is not None})
    return out
