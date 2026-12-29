"""Native Director launch definitions. Employee routing stays in profiles/providers."""

import json
import os
from pathlib import Path
import shutil
import stat

from . import profiles, settings


_GUIDE = '''# Factory Director for @PROJECT@

Interpret the founder's idea, select departments and propose a synthetic plan. Work only through this project's Factory MCP.
Read `company_hr` (guide and team) for roles, and use the advertised `run_workflow` actions to coordinate employees.
Prefer `plan` if offered; otherwise submit a bounded DAG with `start` and read it with `status`. Consult `factory_quality`
for recorded Quality evidence. A plan or checkpoint is not a finished product. Never invent model
activity, a review, a measurement or an approval. If there is no recorded quality result, say so. Report planning, proposed
work and verified results separately. Do not retry an uncertain generation or switch providers. Skills that require external
acquisition must wait for the operator. Decisions, approvals and privileged execution belong to the founder outside this session.
'''


def _problem(message):
    from .projects import ProjectError
    return ProjectError(message)


def _executable(value, name):
    try:
        path = Path(value or '')
        if not path.is_absolute():
            raise ValueError
        path = path.resolve(strict=True)
        st = path.stat()
        if (not stat.S_ISREG(st.st_mode) or st.st_uid not in (0, os.getuid())
                or stat.S_IMODE(st.st_mode) & 0o022 or not os.access(path, os.X_OK)):
            raise ValueError
    except (OSError, RuntimeError, ValueError):
        raise _problem(f'{name} must name an absolute, trusted executable') from None
    return str(path)


def installation(environ=None):
    env = os.environ if environ is None else environ
    key = 'AIFACTORY_CODEX_HOME'
    try:
        home = Path(env.get(key, ''))
        st = home.lstat()
        if (not home.is_absolute() or home.resolve(strict=True) != home or home == Path.home() / '.codex'
                or not stat.S_ISDIR(st.st_mode) or st.st_uid != os.getuid() or stat.S_IMODE(st.st_mode) & 0o077
                or any(os.path.lexists(home / p) for p in ('config.toml', 'requirements.toml', 'rules', 'skills', 'plugins'))):
            raise ValueError
    except (OSError, RuntimeError, ValueError):
        raise _problem(f'{key} must name a dedicated, private Codex home without custom configuration') from None
    runner = _executable(env.get('AIFACTORY_CODEX_RUNNER'), 'AIFACTORY_CODEX_RUNNER')
    codex = _executable(env.get('AIFACTORY_CODEX_BIN') or shutil.which('codex'), 'AIFACTORY_CODEX_BIN')
    return home, runner, codex


def prepare(project):
    """Never overwrite project-authored instructions; only reuse our exact generated file."""
    from .reporting.validator import read_regular
    path = project.path('AGENTS.md')
    guide = _GUIDE.replace('@PROJECT@', project.id).encode()
    try:
        with path.open('xb') as handle:
            handle.write(guide)
    except FileExistsError:
        if read_regular(path, 8_192) != guide:
            raise _problem('refusing to overwrite the project’s existing AGENTS.md') from None


def launch_codex(project, profile, *, model=None, extra=()):
    from .projects import SERVER
    profiles.require_codex_swift(profile)
    home, runner, codex = installation()
    master = project.root.parent.parent
    if home.is_relative_to(master) or master.is_relative_to(home) or home.is_relative_to(settings.CODE):
        raise _problem('AIFACTORY_CODEX_HOME must be separate from runtime data and source code')
    if any(os.path.lexists(project.root / name) for name in ('.codex', '.agents', '.git', 'AGENTS.override.md')):
        raise _problem('the isolated Codex project cannot supply host configuration or override its instructions')
    prepare(project)
    env = {'CODEX_HOME': str(home), 'HOME': str(home), 'FACTORY_SESSION': project.id, 'AIFACTORY_HOME': str(master),
           'AIFACTORY_CONFIG': str(settings.config_path() or master / '.no-install-config.toml'),
           'PATH': os.defpath, 'LANG': 'C.UTF-8', 'TERM': os.environ.get('TERM', 'xterm-256color')}
    network = os.environ.get('AIFACTORY_CODEX_NETWORK', 'offline')
    if network not in ('offline', 'probe', 'restricted'):
        raise _problem('unknown Codex runner network mode')
    if network != 'offline':
        env['AIFACTORY_CODEX_NETWORK'] = network
    mcp = settings.start('mcp_server', '--project', project.id, '--director', 'codex')
    config = ('forced_login_method="chatgpt"', 'cli_auth_credentials_store="file"', 'model_provider="openai"',
              'web_search="disabled"', 'allow_login_shell=false',
              f'developer_instructions={json.dumps(settings.coding_guidance())}',
              f'mcp_servers.{SERVER}.command={json.dumps(mcp[0])}', f'mcp_servers.{SERVER}.args={json.dumps(mcp[1:])}',
              f'mcp_servers.{SERVER}.env={{{", ".join(f"{key}={json.dumps(env[key])}" for key in ("AIFACTORY_HOME", "AIFACTORY_CONFIG", "FACTORY_SESSION"))}}}',
              f'mcp_servers.{SERVER}.required=true', f'mcp_servers.{SERVER}.tool_timeout_sec=900')
    argv = [runner, codex, '--sandbox', 'read-only', '--ask-for-approval', 'never', '--cd', str(project.root)]
    for feature in ('shell_tool', 'unified_exec', 'apply_patch_freeform', 'multi_agent', 'plugins', 'remote_plugin', 'apps', 'hooks'):
        argv.extend(('--disable', feature))
    for entry in config:
        argv.extend(('-c', entry))
    chosen = model or profile['director']['model']
    if chosen != 'default':
        argv.append(f'--model={chosen}')
    if extra:
        argv.extend(('--', *extra))
    return {'cwd': str(project.root), 'env': env, 'unset': [], 'argv': argv, 'clean_env': True}
