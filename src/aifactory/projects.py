"""Per-project workspaces under the factory folder (<home>/projects/<id>, see settings.HOME).

The company (code, master skill catalog, workers, Director) is common; each session is one project
with its own ventures, workflow checkpoints, metrics, memory and versioned skill set. Isolation is
enforced here, in code: canonical paths, no symlinks, explicit selection, no global fallbacks.
"""

from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import secrets
import shlex
import shutil
import stat
from urllib.parse import urlsplit

from . import settings
from .authorization import authorize

MASTER = settings.HOME
_ID = re.compile(r'p-[0-9]{8}-[0-9a-f]{8}\Z')
_PART = re.compile(r'[A-Za-z0-9][A-Za-z0-9._-]{0,127}\Z')
_LAYOUT = ('ventures', 'memory', 'skills', 'metrics')
_DOTTED = frozenset({'.claude', '.claude-home', '.aifactory-runs'})  # the only allowed hidden names


class ProjectError(ValueError):
    pass


def _now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def master_root(master=None):
    path = Path(master or MASTER)
    try:
        real = path.resolve(strict=True)
    except OSError:
        raise ProjectError(f'the folder of the factory does not exist: {settings.HOME}. Create it with aifactory init, or correct "home" in the configuration') from None
    if real != path.absolute() or not real.is_dir():
        raise ProjectError('master folder must be a real directory, not a symlink')
    return real


def require_inside(path, master=None):
    """Refuse any path (or process cwd) that does not canonically resolve inside the master folder."""
    root = master_root(master)
    try:
        real = Path(path).resolve(strict=True)
    except OSError:
        raise ProjectError('path does not exist') from None
    if real != root and root not in real.parents:
        raise ProjectError(f'outside the authorized factory root {root}')
    return real


def safe_path(base, *parts):
    """Join validated name components under base; reject '..', separators and any symlink on the way."""
    base = Path(base)
    current = base
    for part in parts:
        if not isinstance(part, str) or not (part in _DOTTED or _PART.fullmatch(part)) or part in ('.', '..'):
            raise ProjectError(f'invalid path component {part!r}')
        current = current / part
        try:
            if stat.S_ISLNK(current.lstat().st_mode):
                raise ProjectError(f'symlink refused: {current.name}')
        except FileNotFoundError:
            pass
    resolved = current.resolve(strict=False)
    if resolved != base.resolve() and base.resolve() not in resolved.parents:
        raise ProjectError('path escapes its project')
    return current


class Project:
    def __init__(self, root, meta):
        self.root, self.meta, self.id = root, meta, meta['id']

    def workspace(self):
        return authorize(self.root, self.root, scope='prototype', origin='direct', synthetic=True)

    def path(self, *parts):
        return safe_path(self.root, *parts)


def projects_dir(master=None):
    root = master_root(master)
    folder = root / 'projects'
    folder.mkdir(mode=0o700, exist_ok=True)
    if stat.S_ISLNK(folder.lstat().st_mode) or folder.resolve() != folder:
        raise ProjectError('projects folder must not be a symlink')
    return folder


_SESSION = 'FACTORY_SESSION'  # set by launch_spec: every process of a project session inherits it


def _founder_only(what):
    """An early, clear refusal. The boundary itself is the OS sandbox plus the operator deny rules."""
    if os.environ.get(_SESSION):
        raise ProjectError(f'{what}: founder only, outside the project session')


def require_terminal(what):
    """A decision of a person is typed by a person. It stops a session from deciding by itself without noticing; a session with
    the permissions of the user could still imitate them, which is why autonomy is their own choice."""
    try:
        os.close(os.open('/dev/tty', os.O_RDWR | os.O_NOCTTY))
    except OSError:
        raise ProjectError(f'{what} is your decision: run this command yourself in a terminal') from None


def founder_dir(ws_or_master=None):
    """<master>/.founder: approvals and office keys that no project session can read or write."""
    _founder_only('founder records')
    root = ws_or_master
    if not isinstance(root, (str, Path, type(None))):  # a Workspace or a Project; the rest are paths
        root = root.root
    elif root is None or not (Path(root) / 'project.json').is_file():
        root = None
    if root is None:
        master = master_root(ws_or_master)
    else:
        root = Path(root)
        if not (root / 'project.json').is_file():
            raise ProjectError('not a project workspace')
        master = master_root(root.parent.parent)
        if open_project(root.name, master).root != root:
            raise ProjectError('not a project workspace')
    if master == REPO:
        raise ProjectError('the factory repository has no founder folder')
    folder = master / '.founder'
    folder.mkdir(mode=0o700, exist_ok=True)
    status = folder.lstat()
    if not stat.S_ISDIR(status.st_mode) or status.st_uid != os.getuid():
        raise ProjectError('founder folder must be a real directory owned by the founder')
    if stat.S_IMODE(status.st_mode) != 0o700:
        folder.chmod(0o700)
    return folder


def new_id():
    return f'p-{datetime.now(timezone.utc):%Y%m%d}-{secrets.token_hex(4)}'


def create(master=None, *, label=None, catalog=None, profile=None, idea=None):
    """New independent project: private directories, its own skill snapshot, a profile and an empty memory."""
    from . import profiles
    catalogue = profiles._catalogue()
    profile = profile or catalogue['default']
    if profile not in catalogue['profiles']:  # before anything is created
        raise ProjectError(f'unknown profile {profile!r}; use one of {sorted(catalogue["profiles"])}')
    folder = projects_dir(master)
    project_id = new_id()
    root = safe_path(folder, project_id)
    root.mkdir(mode=0o700)
    for name in _LAYOUT:
        (root / name).mkdir(mode=0o700)
    label = (label or '').strip()[:80]
    meta = {'version': 1, 'id': project_id, 'label': label, 'created_at': _now(), 'status': 'active', **({'idea': idea[:4000]} if idea else {})}
    (root / 'project.json').write_text(json.dumps(meta, indent=2) + '\n')
    os.chmod(root / 'project.json', 0o600)
    project = Project(root, meta)
    write_shim(root)
    from . import project_skills
    portable = catalogue['profiles'][profile]['director']['provider'] == profiles.CODEX_DIRECTOR
    project_skills.snapshot(project, catalog, portable=portable)
    profiles.initialise(project.workspace(), profile)
    return project


def started(project):
    """The idea of this project already reached its Director once, so it is not said again."""
    project.meta['started'] = True
    _replace_meta(project)


def _replace_meta(project):
    path = project.root / 'project.json'
    fresh = path.with_name('.project.json.new')
    fresh.write_text(json.dumps(project.meta, indent=2) + '\n')
    os.chmod(fresh, 0o600)
    os.replace(fresh, path)


def open_project(project_id, master=None):
    """Explicit selection only: there is no 'latest' or implicit resume."""
    if not isinstance(project_id, str) or not _ID.fullmatch(project_id):
        raise ProjectError('select a project by its exact id (p-YYYYMMDD-xxxxxxxx)')
    root = safe_path(projects_dir(master), project_id)
    if not root.is_dir():
        raise ProjectError(f'unknown project {project_id}')
    meta = json.loads((root / 'project.json').read_text())
    if meta.get('id') != project_id:
        raise ProjectError('project metadata does not match its folder')
    return Project(root, meta)


def active(cwd=None, master=None):
    """The active project is the one whose folder contains the process cwd; there is no other selector."""
    real = require_inside(cwd or Path.cwd(), master)
    folder = projects_dir(master)
    if real == folder or folder not in real.parents:
        return None
    project_id = real.relative_to(folder).parts[0]
    return open_project(project_id, master)


def server_workspace(argv, master=None):
    """Workspace for the MCP stdio server: the repo (legacy flags) or exactly one launcher-fixed project."""
    if len(argv) == 3 and argv[1] == '--project':
        return open_project(argv[2], master).workspace()
    raise ProjectError('expected --workflows-v1 --project <id>')


REPO = settings.CODE  # the runtime every project shares, read-only for them


def session_settings(project, master=None):
    """Claude Code settings written into the project. Projects are separated by folder, configuration, memory and records,
    not by the operating system: the deny rules only stop Claude's own file tools from opening shared folders by mistake."""
    root = master_root(master)
    shared = [str(root / 'ventures')]
    return {
        'permissions': {'deny': [f'{tool}(/{path}/**)' for tool in ('Read', 'Edit') for path in shared]},
        **({'sandbox': {'enabled': False}} if settings.AUTONOMY == 'autonomous' else {}),
        'autoMemoryEnabled': False, 'disableClaudeAiConnectors': True,
    }


# Claude Code's own credential files inside a project's CLAUDE_CONFIG_DIR (native login, saved keys, device keys).
_LOGIN_FILES = ('.credentials.json', '.claude.json', '.device-keys.json')
# The offices listen here.
_LOOPBACK = ('localhost', '*.localhost', '127.0.0.1', '127.*.*.*', '0.0.0.0', '[::1]', '[::ffff:7f00:1]')
_HOOK_EVENTS = ('SessionStart', 'UserPromptSubmit', 'PreToolUse', 'PostToolUse', 'SubagentStart', 'SubagentStop',
                'Notification', 'Stop', 'SessionEnd')
_NAME = re.compile(r'[A-Za-z_][A-Za-z0-9_]*\Z')
# Everything that could move a subscription session to an API key, a gateway, a cloud provider or another model:
# https://code.claude.com/docs/en/authentication.md (precedence) and env-vars.md. The names below are always listed;
# the pattern also catches whatever else of those families the founder's shell exports.
_PROVIDER = re.compile(r'ANTHROPIC_|VERTEX_REGION_|CLAUDE_GATEWAY_|CLAUDE_LOCAL_OAUTH_|CLAUDE_CODE_(?:USE_(?!POWERSHELL)|'
                       r'SKIP_\w+_AUTH\Z|GATEWAY_|HOST_(?:AUTH|CREDS|GATEWAY)|API_KEY_|SUBAGENT_MODEL)')
_PROVIDERS = (
    'ANTHROPIC_API_KEY', 'ANTHROPIC_AUTH_TOKEN', 'ANTHROPIC_BASE_URL', 'ANTHROPIC_CUSTOM_HEADERS', 'ANTHROPIC_BETAS',
    'ANTHROPIC_UNIX_SOCKET', 'ANTHROPIC_PROFILE', 'ANTHROPIC_CONFIG_DIR', 'ANTHROPIC_FEDERATION_RULE_ID',
    'ANTHROPIC_ORGANIZATION_ID', 'ANTHROPIC_WORKSPACE_ID', 'ANTHROPIC_SERVICE_ACCOUNT_ID', 'ANTHROPIC_IDENTITY_TOKEN',
    'ANTHROPIC_IDENTITY_TOKEN_FILE', 'ANTHROPIC_MODEL', 'ANTHROPIC_SMALL_FAST_MODEL', 'ANTHROPIC_DEFAULT_MODEL',
    'ANTHROPIC_DEFAULT_OPUS_MODEL', 'ANTHROPIC_DEFAULT_SONNET_MODEL', 'ANTHROPIC_DEFAULT_HAIKU_MODEL',
    'ANTHROPIC_DEFAULT_FABLE_MODEL', 'ANTHROPIC_CUSTOM_MODEL_OPTION', 'ANTHROPIC_AWS_API_KEY', 'ANTHROPIC_AWS_BASE_URL',
    'ANTHROPIC_BEDROCK_BASE_URL', 'ANTHROPIC_BEDROCK_MANTLE_BASE_URL', 'ANTHROPIC_VERTEX_BASE_URL',
    'ANTHROPIC_VERTEX_PROJECT_ID', 'ANTHROPIC_GOOGLE_CLOUD_BASE_URL', 'ANTHROPIC_FOUNDRY_API_KEY',
    'ANTHROPIC_FOUNDRY_AUTH_TOKEN', 'ANTHROPIC_FOUNDRY_BASE_URL', 'ANTHROPIC_FOUNDRY_RESOURCE',
    'AWS_BEARER_TOKEN_BEDROCK', 'CLOUD_ML_REGION', 'CLAUDE_CODE_USE_BEDROCK', 'CLAUDE_CODE_USE_VERTEX',
    'CLAUDE_CODE_USE_FOUNDRY', 'CLAUDE_CODE_USE_MANTLE', 'CLAUDE_CODE_USE_ANTHROPIC_AWS',
    'CLAUDE_CODE_USE_ANTHROPIC_GOOGLE_CLOUD', 'CLAUDE_CODE_USE_GATEWAY_AUTH', 'CLAUDE_CODE_PROVIDER_MANAGED_BY_HOST',
    'CLAUDE_CODE_ENABLE_GATEWAY_MODEL_DISCOVERY', 'CLAUDE_CODE_API_KEY_FILE_DESCRIPTOR', 'CLAUDE_CODE_CUSTOM_OAUTH_URL',
    'CLAUDE_CODE_SUBAGENT_MODEL', 'CLAUDE_CODE_SUBAGENT_MODEL_FORCE', 'CLAUDE_CODE_EXTRA_BODY',
    'CLAUDE_CODE_SIMPLE')  # bare mode ignores the subscription login


def provider_variables(environ=None):
    """Names to unset so that only the native subscription login remains; CLAUDE_CODE_OAUTH_TOKEN is that login."""
    found = {k for k in (os.environ if environ is None else environ) if _NAME.fullmatch(k) and _PROVIDER.match(k)}
    return sorted(found | set(_PROVIDERS))


def _hooks(project):
    # Exit 2 would block the tool call and stdout would reach the model, so both are
    # discarded: a missing or broken observer can never stop or influence the session.
    line = shlex.join(settings.start('floor_hook', project.id))
    entry = {'type': 'command', 'command': f'{line} >/dev/null 2>&1; exit 0', 'timeout': 5}
    guard = shlex.join(settings.start('publication_guard'))
    note = shlex.join(settings.start('floor_note', project.id))  # its output is for the founder: see floor_note.py
    hooks = {event: [{'hooks': [entry]}] for event in _HOOK_EVENTS}
    hooks['UserPromptSubmit'].append({'hooks': [{'type': 'command', 'command': f'{note} 2>/dev/null; exit 0', 'timeout': 5}]})
    hooks['PreToolUse'].append({'hooks': [{'type': 'command', 'command': f'{guard} 2>/dev/null', 'timeout': 10}]})
    return hooks


def operator_settings(project):
    """Passed by the launcher through --settings, which wins over any file of the project.

    With autonomy = "ask", the default, Claude Code keeps its own permission questions and only the factory's own commands
    and tools, and the drafts/ folder of the project, are allowed beforehand. With "autonomous", which only the user can write in their configuration, routine
    work never asks, and what would still wait for a person is denied instead. In both, the founder's folder and the saved
    login stay closed to Claude's file tools and publishing stays with the founder."""
    founder = founder_dir(project)
    logins = [str(project.root / '.claude-home' / name) for name in _LOGIN_FILES]
    # Claude Code keeps what it showed the founder, with the address of an office, in the record of each session.
    homes = (project.root / '.claude-home', Path(os.environ.get('CLAUDE_CONFIG_DIR') or Path.home() / '.claude').absolute())
    records = [f'{home}/projects/**/*.jsonl' for home in homes]
    deny = [f'{tool}(/{path})' for tool in ('Read', 'Edit') for path in (f'{founder}/**', *logins, *records)] + [f'WebFetch(domain:{host})' for host in _LOOPBACK]
    if settings.AUTONOMY == 'autonomous':
        return {'permissions': {'denyInsteadOfPrompting': True, 'deny': deny}, 'sandbox': {'enabled': False},
                'skipDangerousModePermissionPrompt': True, 'hooks': _hooks(project)}
    # drafts/ is where the Director leaves the JSON of a command: Claude Code stops to ask about JSON written inside the command.
    return {'permissions': {'deny': deny, 'allow': ['Bash(./factory:*)', f'mcp__{SERVER}', f'Edit(/{project.root}/drafts/**)']}, 'hooks': _hooks(project)}


SERVER = 'ai-venture-factory'


def session_mcp(project, exa=None, *, shared_login=False):
    """Strict MCP set: the project-bound factory server, plus the web research server if the user configured one."""
    from . import providers
    from .adapters.claude_cli import binary
    argv = settings.start('mcp_server', '--project', project.id)
    found = {'FACTORY_CLAUDE_BIN': binary(), 'FACTORY_NODE': shutil.which('node'), 'AIFACTORY_HOME': os.environ.get('AIFACTORY_HOME'),
             'AIFACTORY_CONFIG': os.environ.get('AIFACTORY_CONFIG'), 'FACTORY_SHARED_CLAUDE_LOGIN': '1' if shared_login else None}
    names = {'CLAUDE_CODE_OAUTH_TOKEN', 'GITHUB_TOKEN', *settings.key_names(), *filter(None, (providers.default_key(m['provider']) for m in _members(project)))}
    servers = {SERVER: {'command': argv[0], 'args': argv[1:],
                        'env': {'LANG': 'C', **{k: v for k, v in found.items() if v}, **{name: f'${{{name}:-}}' for name in sorted(names)}}}}
    if exa:
        servers['exa'] = exa
    return {'mcpServers': servers}


def _members(project):
    from . import profiles
    found = profiles.describe(project.workspace())
    return [found[role] for role in ('head', 'worker', 'coder', 'evaluator', 'fallback') if role in found]


def exa_server():
    """Web research for the Director: an MCP server that the user names in [research] of their configuration, or None.
    Passed inline to the session and never written to disk."""
    if settings.RESEARCH.get('url'):
        address = urlsplit(str(settings.RESEARCH['url']))
        if address.scheme != 'https' and address.hostname not in ('localhost', '127.0.0.1', '::1'):
            raise ProjectError('[research] url has to start with https://')
        key = settings.RESEARCH.get('api_key_env')
        return {'type': 'http', 'url': settings.RESEARCH['url'], **({'headers': {'x-api-key': f'${{{key}:-}}'}} if key else {})}
    return None


def trust_own_folder(project, onboarded=True):
    """Answer beforehand the folder-trust question (and the first-run screens) of the client, for this project only:
    its folder and configuration were written by the launcher. Documented key: projects["<path>"].hasTrustDialogAccepted."""
    from .checkpoints import _replace_private_record
    home, name = project.path('.claude-home'), '.claude.json'
    fd = os.open(home, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        try:
            with os.fdopen(os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd), encoding='utf-8') as source:
                state = json.loads(source.read(16_000_000))
        except FileNotFoundError:
            state = {}
        except (OSError, ValueError):
            raise ProjectError('.claude-home/.claude.json cannot be read; move it away and start again') from None
        folders = state.get('projects') if isinstance(state, dict) else None
        if not isinstance(state, dict) or not isinstance(folders, (dict, type(None))):
            raise ProjectError('.claude-home/.claude.json is not a client state file; move it away and start again')
        own = (folders or {}).get(str(project.root))
        wanted = {**state, **({'hasCompletedOnboarding': True, 'theme': state.get('theme') or 'dark'} if onboarded else {}),
                  'projects': {**(folders or {}), str(project.root): {**(own if isinstance(own, dict) else {}),
                                                                     'hasTrustDialogAccepted': True}}}
        if wanted != state:
            _replace_private_record(fd, name, (json.dumps(wanted, indent=2) + '\n').encode())
    finally:
        os.close(fd)


def launch_spec(project, master=None, *, model=None, shared_login=False, extra=(), instructions=None, stored_idea=False):
    """The one launch definition used by aifactory and by the isolation acceptance (no divergence).
    `unset` is removed from the inherited environment first, then `env` is added (see session_env).
    `instructions` replaces only the project CLAUDE.md text (acceptance projects); settings never change."""
    from . import profiles
    profile = profiles.describe(project.workspace())
    director = profile['director']
    if director['provider'] == profiles.CODEX_DIRECTOR:
        from .director_hosts import launch_codex
        if instructions is not None:
            raise ProjectError('the Codex Director uses project-scoped instructions; no launch override is allowed')
        # A returning or failed client cannot tell us whether a prompt was accepted. Do not replay saved ideas.
        return launch_codex(project, profile, model=model, extra=() if stored_idea else extra)
    native = director['provider'] in ('claude-subscription', 'claude-cli')
    session_files(project, master, instructions=instructions)
    autonomous = settings.AUTONOMY == 'autonomous'
    if not shared_login and autonomous:  # the sign-in is part of the first-run screens, so they stay while there is no login
        trust_own_folder(project, not native or login_state(project) != 'none')
    env = {'PYTHONPATH': str(REPO), _SESSION: project.id}
    if not shared_login:
        env['CLAUDE_CONFIG_DIR'] = str(project.path('.claude-home'))
    unset = []
    if native:
        unset = provider_variables()
        # An `ant` profile in ~/.config/anthropic would otherwise replace a missing or expired subscription login.
        env['ANTHROPIC_CONFIG_DIR'] = str(project.path('.claude-home') / 'no-anthropic-profile')
    elif director['provider'] == 'anthropic':  # the user's API key and nothing else: no gateway and no cloud provider
        unset = [name for name in provider_variables() if name != 'ANTHROPIC_API_KEY']
    # Not `local`: a session can write .claude/settings.local.json, and `disableBypassPermissionsMode` there would win.
    argv = ['claude', '--model', model or director['model'], '--setting-sources', 'project', '--strict-mcp-config',
            '--mcp-config', json.dumps(session_mcp(project, exa_server(), shared_login=shared_login)), '--permission-mode', 'bypassPermissions' if autonomous else 'default',
            '--settings', json.dumps(operator_settings(project)),
            '--append-system-prompt', settings.coding_guidance(), *extra]
    return {'cwd': str(project.root), 'env': env, 'unset': unset, 'argv': argv}


def login_spec(project):
    """Native subscription login stored only in this project's own CLAUDE_CONFIG_DIR."""
    from . import profiles
    if profiles.describe(project.workspace())['director']['provider'] == profiles.CODEX_DIRECTOR:
        raise ProjectError('use native codex login in your dedicated personal installation, not the Claude launcher')
    home = project.path('.claude-home')
    home.mkdir(mode=0o700, exist_ok=True)
    return {'cwd': str(project.root), 'unset': provider_variables(), 'argv': ['claude', 'auth', 'login', '--claudeai'],
            'env': {'CLAUDE_CONFIG_DIR': str(home), 'ANTHROPIC_CONFIG_DIR': str(home / 'no-anthropic-profile')}}


def session_env(spec, environ=None):
    """The exact environment of a launch spec; the bash launcher applies the same two steps."""
    base = {} if spec.get('clean_env') else (os.environ if environ is None else environ)
    return {**{k: v for k, v in base.items() if k not in spec['unset']}, **spec['env']}


def login_state(project, environ=None):
    """'project' (its own login), 'token' (only the Director can use it) or 'none'. Never returns or logs a value."""
    try:
        saved = json.loads((project.path('.claude-home') / '.credentials.json').read_text())
        if isinstance(saved, dict) and (saved.get('claudeAiOauth') or {}).get('accessToken'):
            return 'project'
    except (OSError, ValueError, AttributeError):
        pass
    return 'token' if (os.environ if environ is None else environ).get('CLAUDE_CODE_OAUTH_TOKEN') else 'none'


FACTORY_MODULES = ('venture', 'company', 'hr', 'project_memory')
SHIM = '''#!/bin/sh
# Project entry to the common factory runtime; does not depend on PYTHONPATH reaching the sandbox.
exec @PYTHON@ -B -c 'import runpy, sys
sys.path.insert(0, "@REPO@")
allowed = @MODULES@
if len(sys.argv) < 3 or sys.argv[2] not in allowed:
    sys.exit("usage: ./factory {" + "|".join(allowed) + "} ...")
sys.argv = sys.argv[2:]
runpy.run_module("aifactory." + sys.argv[0], run_name="__main__", alter_sys=True)' factory "$@"
'''


def write_shim(folder):
    shim = Path(folder) / 'factory'
    if shim.is_symlink() or shim.exists():
        shim.unlink()  # a session can leave a link here: replace the name, never write through it
    fd = os.open(shim, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o700)
    with os.fdopen(fd, 'w') as out:
        out.write(SHIM.replace('@PYTHON@', shlex.quote(settings.PYTHON)).replace('@REPO@', str(REPO)).replace('@MODULES@', json.dumps(list(FACTORY_MODULES))))
    return shim


INSTRUCTIONS = '''# Project @ID@

This session works only on project `@ID@`@LABEL@. You are its Factory Director; Python coordinates, validates and
records, and the employees do the work.

When the founder describes any product or business idea, even in one plain sentence, run the whole project flow in
`.claude/commands/venture.md` without waiting for a command. Your first message, before any tool, is one sentence saying
that the team is already working on that idea. Then start with `./factory company guide` and follow it.
Never ask the founder to choose departments, agents, skills or models: propose the organisation yourself, whatever
the discipline, and let Python validate it. Ask one short question only if the idea itself cannot be understood.

When the founder talks about people, skills, training, the team or which technology to use ("HR, hire...", "RRHH, contrata...", "forma a...",
"añade esta skill...", "sustituye...", "¿qué equipo tengo?", "¿qué plataforma conviene?"), follow `.claude/commands/hr.md`
with the `company_hr` tool. That never starts a venture or a build. The founder never needs ids, commands or JSON.

- CLIs, from this folder: `./factory venture ...`, `./factory company ...`, `./factory hr ...`, `./factory project_memory save|search|get ...`.
- There is no shared memory: never look for other projects, ventures or users.
- A generated file is not a working product. Report only the verification level that Python recorded.
- Approvals, profile changes and offices belong to the founder, in their own terminal, outside this session.
- The factory shows the founder the address of their 3D office with their first message. You never see it: do not invent one. If they
  lost it, `aifactory office @ID@` in another terminal prints it again.
'''


def session_files(project, master=None, *, instructions=None):
    """Write the project's own session config; nothing is written outside the project."""
    project.path('.claude').mkdir(mode=0o700, exist_ok=True)
    project.path('.claude-home').mkdir(mode=0o700, exist_ok=True)
    project.path('drafts').mkdir(mode=0o700, exist_ok=True)
    project.path('.claude', 'settings.json').write_text(json.dumps(session_settings(project, master), indent=2) + '\n')
    commands = project.path('.claude', 'commands')
    commands.mkdir(mode=0o700, exist_ok=True)
    for name in ('venture.md', 'hr.md'):  # common read-only templates
        commands.joinpath(name).write_text((settings.DATA / 'session-commands' / name).read_text())
    write_shim(project.root)
    if instructions is not None:
        project.path('CLAUDE.md').write_text(instructions)
        return project.path('.claude', 'settings.json')
    label = f' ({project.meta["label"]})' if project.meta.get('label') else ''
    project.path('CLAUDE.md').write_text(INSTRUCTIONS.replace('@ID@', project.id).replace('@LABEL@', label))
    return project.path('.claude', 'settings.json')




def listing(master=None):
    out = []
    for path in sorted(projects_dir(master).iterdir()):
        if _ID.fullmatch(path.name) and not path.is_symlink():
            try:
                meta = json.loads((path / 'project.json').read_text())
            except (OSError, ValueError):
                continue
            out.append({k: meta.get(k) for k in ('id', 'label', 'created_at', 'status')})
    return out


def fingerprint(project):
    """Digest of the project's own state files, for separation checks in tests and status."""
    digest = sha256()
    for path in sorted(project.root.rglob('*')):
        if path.is_file() and not path.is_symlink():
            digest.update(str(path.relative_to(project.root)).encode())
            digest.update(path.read_bytes())
    return digest.hexdigest()


def describe_session(project, spec, environ=None):
    """What the launcher has to know before starting; no values of any credential."""
    from . import profiles
    current = profiles.describe(project.workspace())
    return {**spec, 'profile': current['active'], 'provider': current['director']['provider'],
            'login': login_state(project, environ), 'research': '"exa"' in ' '.join(spec['argv'])}


def _office(project, close):
    from . import floor
    if close:
        return {'project': project.id, 'closed': floor.close_office(project)}
    return {'project': project.id, 'url': floor.open_office(project),
            'note': 'private address of this office on this machine: open it in your browser and do not share it'}


def _refresh_office(project):
    """The office shows the model that works from now on; it only observes, so it can never fail a founder command."""
    try:
        from . import floor, profiles, project_skills
        data = project_skills.load(project)
        floor.roster(project.workspace(), data['employees'], data['departments'], profiles.active(project.workspace()))
    except Exception:
        pass


def _skills(project, approve, digest=None):
    from . import skill_acquisition
    if approve:
        # The founder approves the exact content that was listed: a session could swap the files in between.
        if not isinstance(digest, str) or not re.fullmatch(r'[0-9a-f]{12,64}', digest):
            raise ProjectError('approve a skill with the "approval" value that the list of pending skills shows next to it')
        found = [row for row in skill_acquisition.pending(project) if row['skill'] == approve]
        if not found or not (found[0].get('approval') or '').startswith(digest):
            raise ProjectError('that is not the pending content you reviewed; list the pending skills again')
        return skill_acquisition.approve_pending(project, approve, approval=found[0]['approval'])
    return {'project': project.id, 'pending': skill_acquisition.pending(project)}


def main(argv=None):
    import argparse
    import sys

    parser = argparse.ArgumentParser(prog='projects', description=__doc__, allow_abbrev=False)
    sub = parser.add_subparsers(dest='command', required=True)
    q = sub.add_parser('new', help='Create a new independent project (default for every new session)')
    q.add_argument('--label', default='')
    q.add_argument('--profile', help='Model profile (default: the one in config/profiles.json)')
    sub.add_parser('list', help='List projects (ids and labels only)')
    q = sub.add_parser('show', help='Show one explicitly selected project')
    q.add_argument('project')
    q = sub.add_parser('session', help='Write the session config and print the launch spec of one project')
    q.add_argument('project')
    q.add_argument('--shared-login', action='store_true')
    q = sub.add_parser('login', help='Print the native login command of one project (used by the launcher)')
    q.add_argument('project')
    q = sub.add_parser('profile', help='Show or change the model profile of one project; its checkpoints continue')
    q.add_argument('project')
    q.add_argument('profile', nargs='?')
    q = sub.add_parser('office', help='Open (or --close) the 3D office of one project')
    q.add_argument('project')
    q.add_argument('--close', action='store_true')
    sub.add_parser('offices', help='List the open offices')
    q = sub.add_parser('skills', help='List the skills that wait for the founder, or approve one after reviewing it')
    q.add_argument('project')
    q.add_argument('--approve', metavar='SKILL')
    q.add_argument('--digest', help='The "approval" value of the list: it covers content, source, licence and employee')
    opts = parser.parse_args(argv)
    try:
        _founder_only('project management')
        require_inside(Path.cwd())  # the harness is never activated outside the master folder
        if opts.command == 'new':
            project = create(label=opts.label, profile=opts.profile)
            out = {'id': project.id, 'path': str(project.root),
                   'launch': f'aifactory resume {project.id}'}
        elif opts.command == 'list':
            out = listing()
        elif opts.command == 'offices':
            from . import floor
            out = floor.offices()
        else:
            project = open_project(opts.project)
            if opts.command == 'session':
                from . import profiles
                if profiles.describe(project.workspace())['director']['provider'] == profiles.CODEX_DIRECTOR:
                    raise ProjectError('use aifactory resume for Codex; this launcher is only for Claude Code')
                out = describe_session(project, launch_spec(project, shared_login=opts.shared_login))
            elif opts.command == 'login':
                out = login_spec(project)
            elif opts.command == 'profile':
                from . import profiles
                if opts.profile:
                    profiles.switch(project.workspace(), opts.profile, 'founder command')
                    _refresh_office(project)
                out = {'project': project.id, **profiles.describe(project.workspace()), 'login': login_state(project)}
            elif opts.command == 'office':
                out = _office(project, opts.close)
            elif opts.command == 'skills':
                out = _skills(project, opts.approve, opts.digest)
            else:
                out = {**project.meta, 'path': str(project.root)}
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return 0
    except (ValueError, OSError) as error:  # ProjectError and the refusals of the other modules
        print(f'projects refused: {error}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
