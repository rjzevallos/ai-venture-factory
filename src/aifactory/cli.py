"""aifactory: one command for the person who owns the factory.

Every session is one independent project. The Director works in Claude Code; this command creates, opens, inspects and
updates projects, and records the decisions that belong to a person (approving, paying attention to skills, choosing models).
"""

import argparse
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys

try:
    from . import settings
except ValueError as wrong:  # the configuration is read once, here: say what to correct instead of a traceback
    sys.exit(f'aifactory: {wrong}')

VERSION = '0.1.0-alpha.1'


class CliError(ValueError):
    pass


def _print(value):
    print(json.dumps(value, indent=2, ensure_ascii=False))


def _table(rows, head):
    if not rows:
        return
    widths = [max(len(str(r[n])) for r in (head, *rows)) for n in range(len(head))]
    for row in (head, *rows):
        print('  '.join(str(cell).ljust(width) for cell, width in zip(row, widths)).rstrip())


# --- projects ----------------------------------------------------------------------------------------------------

def _home():
    try:
        settings.HOME.mkdir(mode=0o700, parents=True, exist_ok=True)
    except OSError as error:
        raise CliError(f'the folder {settings.HOME} cannot be created ({error.strerror}): correct "home" in {settings.config_path() or settings.USER_CONFIG}') from None


def _known():
    """The projects of the owner; none while the folder of the factory does not exist yet."""
    from . import projects
    return projects.listing() if (settings.HOME / 'projects').is_dir() else []


def _pick(wanted):
    """A project by its id, the start of its id or its label; without a name, the current folder's or the only one."""
    from . import projects
    known = _known()
    if wanted:
        found = [r for r in known if r['id'] == wanted] or [r for r in known if r['id'].startswith(wanted) or (r['label'] or '').lower() == wanted.lower()]
    else:
        here = Path.cwd().resolve()
        found = [r for r in known if (settings.HOME / 'projects' / r['id']).resolve() in (here, *here.parents)] or known
    if len(found) == 1:
        return projects.open_project(found[0]['id'])
    if not known:
        raise CliError('there are no projects yet: aifactory new "my first idea"')
    rows = found or known
    raise CliError((f'no project matches "{wanted}". Yours:' if wanted and not found else 'several projects match, use the id:' if wanted else 'say which project:')
                   + ''.join(f'\n  {r["id"]}  {r["label"] or "no name"}' for r in rows[:8]) + ('\n  ... see aifactory list' if len(rows) > 8 else ''))


def _venture(project, slug):
    """The name of a venture that exists, or an answer that says which ones do."""
    from . import venture
    known = [row['slug'] for row in venture.listing(project.workspace())]
    if slug not in known:
        raise CliError(f'{project.id} has no venture called "{slug}". ' + (f'It has: {", ".join(known)}' if known else f'It has none yet: aifactory resume {project.id}'))
    return slug


def _enter(project, module, argv):
    """Run one module of the factory for a project. It is the installed code, never a file of the project folder."""
    import importlib
    os.chdir(project.root)
    sys.exit(importlib.import_module('.' + module, __package__).main(argv))


def _claude():
    if shutil.which('claude') is None:
        raise CliError('Claude Code is not installed or is not in your PATH: https://code.claude.com/docs/en/setup')


def _open_office(project):
    """The address of the 3D office of this project, or None: it only observes, so it can never stop a project from opening."""
    from . import floor
    try:
        return floor.open_office(project)
    except Exception:
        return None


def _launch(project, idea=None):
    from . import floor, projects
    spec = projects.launch_spec(project, shared_login=settings.CLAUDE_LOGIN == 'shared' or os.environ.get('FACTORY_SHARED_CLAUDE_LOGIN') == '1',
                                extra=(idea,) if idea else (), stored_idea=True)
    if spec.get('clean_env'):
        message = 'Say what you want in Codex; saved ideas are not sent or replayed automatically'
    else:
        _claude()
        if idea:
            projects.started(project)
        message = 'Your idea goes in with the session' if idea else 'Say what you want in your own words'
    office = _open_office(project)  # one for each project; the session shows its address with the first words of the founder
    if spec.get('clean_env'):  # this host has no hook that could show it
        print(floor.said(project, office), file=sys.stderr)
    print(f'Project {project.id}. {message}; come back with: aifactory resume {project.id}', file=sys.stderr)
    env = projects.session_env(spec)
    os.chdir(spec['cwd'])
    os.execvpe(spec['argv'][0], spec['argv'], env)


def _one_line(text):
    """An idea as one line that only says something: without colour codes, and without a first dash that a program would take for an option."""
    plain = re.sub(r'\x1b\[[0-9;]*[A-Za-z]', '', text)
    return ' '.join(''.join(c if c.isprintable() else ' ' for c in plain).split()).lstrip('-\u2013\u2014 ')


def new(opts):
    from . import projects
    if settings.supported():
        raise CliError(settings.supported())
    idea = _one_line(' '.join(opts.idea))
    if opts.idea and not idea:
        raise CliError('the idea is empty: aifactory new "my idea in a few words", or only aifactory new to say it inside')
    if opts.name and any((r['label'] or '').lower() == opts.name.lower() for r in _known()):
        raise CliError(f'there is already a project called "{opts.name}": continue it with aifactory resume "{opts.name}", or choose another name')
    criteria = None
    if opts.criteria:
        try:
            criteria = Path(opts.criteria).expanduser().read_bytes()
        except OSError as error:
            raise CliError(f'the criteria file cannot be read: {error.strerror}') from None
        if not criteria.strip() or len(criteria) > 32_000:
            raise CliError('the criteria file is empty or longer than 32,000 bytes')
    from . import profiles
    catalog = profiles._catalogue()
    profile_name = opts.profile or catalog['default']
    if profile_name not in catalog['profiles']:
        raise projects.ProjectError(f'unknown profile {profile_name!r}; use one of {sorted(catalog["profiles"])}')
    profile = catalog['profiles'][profile_name]
    is_codex = profile['director']['provider'] == profiles.CODEX_DIRECTOR
    if not opts.no_start:
        if is_codex:
            from . import director_hosts
            profiles.require_codex_swift(profile)
            director_hosts.installation()  # refuse an unconfigured host before creating a project
        else:
            _claude()  # before anything is created
    _home()
    label = opts.name or ' '.join(idea.split()[:8]).rstrip('.,;:')
    project = projects.create(label=label, profile=opts.profile, idea=idea)
    if criteria is not None:
        (project.root / 'criteria.md').write_bytes(criteria)  # the first venture of the project takes them
    if opts.no_start:
        if is_codex:
            from .director_hosts import prepare
            prepare(project)
        else:
            projects.session_files(project)
        return _print({'id': project.id, 'path': str(project.root), 'open': f'aifactory resume {project.id}'})
    _launch(project, idea or None)


def resume(opts):
    """Open a project again. An idea that never reached a session goes in with it, once."""
    project = _pick(opts.project)
    _launch(project, None if project.meta.get('started') else _one_line(str(project.meta.get('idea') or '')) or None)


def listing(opts):
    from . import profiles, projects, venture
    rows = []
    for row in _known():
        project = projects.open_project(row['id'])
        ventures = venture.listing(project.workspace())
        rows.append((row['id'], row['label'] or '-', profiles.active(project.workspace()), len(ventures), (row['created_at'] or '')[:10]))
    _table(rows, ('project', 'label', 'profile', 'ventures', 'created'))
    if not rows:
        print('No projects yet. Start with: aifactory new "my first idea"')


# --- people ------------------------------------------------------------------------------------------------------

def employees(opts):
    from . import hr
    team = hr.team(_pick(opts.project))
    if opts.json:
        return _print(team)
    _table([(p['title'], p['department'], p['state'], ', '.join(s['id'] for s in p['skills'])[:60] or '-', p['work']) for p in team['people']],
           ('employee', 'department', 'state', 'skills', 'tasks'))
    for gap in team['gaps']:
        print(f'missing: {gap["employee"]}: {gap["missing"]} ({gap["why"]})')


def departments(opts):
    from . import company, hr
    project = _pick(opts.project)
    data = hr.ensure(project)
    people = {p['id']: p for p in company.staff(data)}
    _table([(d['name'], people[d['head']]['title'], sum(e['department'] == i and e.get('status', 'active') == 'active' for e in data['employees']),
             'every project' if i in company.BASE_DEPARTMENTS or d.get('origin') == 'factory' else 'this project') for i, d in data['departments'].items()],
           ('department', 'head', 'people', 'scope'))


def skills(opts):
    from . import projects, skill_acquisition
    project = _pick(opts.project)
    if opts.approve:
        projects.require_terminal('Approving a skill')
        if not opts.approval:
            raise CliError('copy the approval value of the list: aifactory skills <project> --approve <skill> --approval <value>')
        return _print(projects._skills(project, opts.approve, opts.approval))
    status = skill_acquisition.tool(project, {'action': 'status'})
    _table([(s['skill'], s['status'], s['version'], s['license'], ', '.join(s['employees'])[:60]) for s in status['skills']],
           ('skill', 'state', 'version', 'licence', 'used by'))
    waiting = projects._skills(project, None)['pending']
    if waiting:
        print('\nWaiting for your decision (read the folder before approving):')
        _print(waiting)


# --- installation ------------------------------------------------------------------------------------------------

_CONFIG = '''# AI Venture Factory. Everything here is optional; projects cannot change it.
home = "{home}"

# "ask": Claude Code asks before acting, as usual. "autonomous": routine work never asks (bypassPermissions, no Bash
# sandbox) and publishing still stays with you. Choose it only on a machine and with ideas you trust.
autonomy = "{autonomy}"

# "shared": projects and employees use the login of your own Claude Code. "project": each project signs in on its own.
claude_login = "shared"

# Who directs and who works. Built in: "opus". Models are provider:model.
# profile = "mixed"
# [profiles.mixed]
# director = "claude-cli:claude-opus-5-6"     # the session; claude-cli, anthropic (API key) or gateway
# worker = "openai:gpt-6.2-sol"               # writes drafts and files
# coder = "lmstudio:qwen4-coder"              # optional: writes the programs instead of the worker
# evaluator = "claude-cli:claude-opus-5-6"    # judges samples and products; should see pictures
# head = "claude-cli:claude-opus-5-6"         # optional: heads review the drafts of their department
# fallback = "ollama:qwen3"                   # optional: when the worker is certain to have refused

# Keys are read from the environment variable named here. Never write a key in this file.
# [providers.lmstudio]
# type = "openai-compatible"                  # anthropic, openai, openai-compatible, ollama or claude-cli
# base_url = "http://127.0.0.1:1234/v1"
# context = 32768

# Limits of the employees; 0 means none.
# [limits]
# tokens_per_project = 2000000
# generations_per_project = 300
# concurrency = 2

# Web research for the Director through an MCP server, for example Exa.
# [research]
# url = "https://mcp.exa.ai/mcp"
# api_key_env = "EXA_API_KEY"
'''


def init(opts):
    path = settings.config_path() or settings.USER_CONFIG
    if path.exists():
        if not os.environ.pop('AIFACTORY_JUST_WRITTEN', None):
            print(f'Configuration kept: {path}')
        if opts.home or opts.autonomous:
            print('  --home and --autonomous only write a new configuration: edit that file to change them')
    else:
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        home = str(Path(opts.home).expanduser().absolute()) if opts.home else os.environ.get('AIFACTORY_HOME') or '~/ai-venture-factory'
        path.write_text(_CONFIG.format(home=home.replace('\\', '/').replace('"', ''), autonomy='autonomous' if opts.autonomous else 'ask'))
        print(f'Configuration written: {path}', flush=True)
        os.environ['AIFACTORY_JUST_WRITTEN'] = '1'
        os.execv(settings.PYTHON, [*settings.start('cli'), 'init'])  # read it from the start
    _home()
    print(f'Projects live in: {settings.HOME}')
    print(f'Autonomy: {settings.AUTONOMY}' + (' (Claude Code asks before acting)' if settings.AUTONOMY == 'ask' else ' (routine work never asks: your choice)'))
    if not settings.PROFILE:  # nobody chose yet
        _recommend(ask=True)
    if sys.stdin.isatty() and shutil.which('npm') and not (settings.OFFICE / 'dist' / 'index.html').is_file():
        print('\nTo watch your company in 3D while it works:')
        try:
            setup(argparse.Namespace(yes=False))
        except OSError as error:  # optional: the rest of the installation is complete
            print(f'The optional components were not installed: {error}')
    ready = (settings.OFFICE / 'dist' / 'index.html').is_file()
    print('Next: ' + ('' if ready else 'aifactory setup   (skills search and 3D office), ') + 'aifactory doctor, aifactory new')


def _configuration():
    path = settings.config_path()
    return 'defaults' if path is None else path if path.is_file() else f'{path} (not written yet: aifactory init)'


def _login():
    try:
        done = subprocess.run(['claude', 'auth', 'status'], capture_output=True, text=True, timeout=20, stdin=subprocess.DEVNULL)
        data = json.loads(done.stdout)
        return bool(data.get('loggedIn')), f'signed in ({data.get("authMethod") or "unknown method"})' if data.get('loggedIn') else 'not signed in: run claude'
    except (OSError, ValueError, subprocess.SubprocessError):
        return False, 'the login could not be checked: run claude'


def checks():
    """[(needed or optional, name, ok, detail)] of this machine."""
    from . import floor, skill_acquisition, toolchains
    from .broker import isolation, sandbox_run
    unsupported = settings.supported()
    rows = [('needed', 'system', unsupported is None, unsupported or f'{platform.system()} {platform.machine()}, Python {platform.python_version()}')]
    claude = shutil.which('claude')
    rows.append(('needed', 'Claude Code', claude is not None, claude or 'https://code.claude.com/docs/en/setup'))
    if claude:
        rows.append(('needed', 'Claude login', *_login()))
    place = next(p for p in (settings.HOME / 'projects', settings.HOME, *settings.HOME.parents) if p.exists())
    rows.append(('needed', 'projects folder', os.access(place, os.W_OK), str(settings.HOME) if os.access(place, os.W_OK) else
                 f'{place} cannot be written: correct "home" in {settings.config_path() or settings.USER_CONFIG}'))
    rows.append(('needed', 'git', shutil.which('git') is not None, shutil.which('git') or 'install git'))
    node = sandbox_run.find_node()
    rows.append(('optional', 'Node 22.20+', node is not None, str(node) if node else 'skills search, 3D office and page checks need it: https://nodejs.org'))
    if unsupported is None:
        probe = isolation.run_probe()
        rows.append(('optional', 'isolation', probe.status == 'observed', 'Bubblewrap works' if probe.status == 'observed' else
                     f'{probe.reason}: without it generated work is written but never run. Install bubblewrap and allow user namespaces'))
    try:
        skill_acquisition._node()
        rows.append(('optional', 'skills search', True, f'skills {skill_acquisition.PACKAGE_VERSION}'))
    except ValueError:
        rows.append(('optional', 'skills search', False, 'aifactory setup'))
    try:
        floor._check_upstream(floor.UPSTREAM)
        rows.append(('optional', '3D office', True, 'Agent Floor'))
    except ValueError:
        rows.append(('optional', '3D office', False, 'aifactory setup'))
    rows.append(('optional', 'web research', True, 'your own server' if settings.RESEARCH.get('url') or _personal_research() else
                 'the web search of Claude Code; [research] in the configuration can name another one'))
    for tool in ('godot', 'chromium', 'openscad'):
        found = toolchains.status(tool)
        rows.append(('optional', found['name'], found['state'] == 'ready', found['state'] if found['state'] not in ('installable', 'absent') else 'installed when a project chooses it' if found['state'] == 'installable' else
                     'pages and services are not opened without it: npx playwright install chromium-headless-shell' if tool == 'chromium' else 'not here'))
    return rows


def _personal_research():
    from . import projects
    return projects.exa_server() is not None


def _offline_doctor(opts):
    import importlib.util
    system = platform.system()
    runtime_block = settings.supported()
    missing = [name for name in ('ssl', 'sqlite3') if importlib.util.find_spec(name) is None]
    core_ok = not runtime_block and not missing
    isolate = {'state': 'blocked', 'generated_work': 'blocked', 'reason': runtime_block or 'bubblewrap-not-available'}
    if core_ok and system == 'Linux' and shutil.which('bwrap'):
        from .broker.isolation import run_probe
        probe = run_probe()
        isolate = {'state': probe.status, 'reason': probe.reason,
                   'generated_work': 'requires-task-gates' if probe.status == 'observed' else 'blocked'}
    data = {'system': system, 'architecture': platform.machine(), 'python': platform.python_version(),
            'environment': 'WSL' if system == 'Linux' and 'microsoft' in platform.release().casefold() else 'native',
            'core': {'state': 'supported-runtime' if core_ok else 'unsupported',
                     'reason': runtime_block or ('missing Python modules: ' + ', '.join(missing) if missing else 'existing Linux runtime gate')},
            'isolation': isolate, 'authentication': 'not-checked',
            'optional_tools': {**{name: 'found' if shutil.which(name) else 'not-found'
                                  for name in ('claude', 'codex', 'opencode', 'node', 'git', 'bash', 'pwsh', 'bwrap')},
                               'strata_required': False, 'gpu_required': False}}
    if opts.json:
        _print(data)
    else:
        _table([('Core', data['core']['state'], data['core']['reason']),
                ('Isolation', isolate['state'], isolate['reason']),
                ('Authentication', 'not checked', 'no provider or login contacted')], ('capability', 'state', 'detail'))
        _table([(name, state) for name, state in data['optional_tools'].items() if isinstance(state, str)], ('optional tool', 'detection'))
    return 0 if core_ok else 1


def doctor(opts):
    if opts.offline:
        return _offline_doctor(opts)
    rows = checks()
    if opts.json:
        _print([dict(zip(('need', 'name', 'ok', 'detail'), row)) for row in rows])
    else:
        _table([('ok' if ok else 'MISSING' if need == 'needed' else '-', name, detail) for need, name, ok, detail in rows], ('', 'what', 'detail'))
        print(f'\nConfiguration: {_configuration()} · projects: {settings.HOME} · autonomy: {settings.AUTONOMY}')
    return 0 if all(ok for need, _, ok, _ in rows if need == 'needed') else 1


def setup(opts):
    print('This downloads two optional components, only for this program and only from their own sources:\n'
          '  skills search   `skills` 1.12.2 and three small packages, about 6 MB   registry.npmjs.org\n'
          '  3D office       Agent Floor at one reviewed commit, built here (its build tools are fetched for that and removed)   github.com, registry.npmjs.org\n'
          f'They go to {settings.BRIDGE.parent}. Nothing is installed for the whole system. Without them everything else works.')
    if not opts.yes:
        try:
            agreed = sys.stdin.isatty() and input('Download them? [y/N] ').strip().lower() in ('y', 'yes', 's', 'si', 'sí')
        except EOFError:
            agreed = False
        if not agreed:
            print('Nothing was downloaded. To accept it: aifactory setup --yes')
            return 1
    script = settings.DATA / 'scripts' / 'install_components.sh'
    env = {**os.environ, 'AIFACTORY_BRIDGE': str(settings.BRIDGE), 'AIFACTORY_OFFICE': str(settings.OFFICE), 'AIFACTORY_PYTHON': settings.PYTHON}
    return subprocess.run(['bash', str(script)], env=env, check=False).returncode


def _recommend(apply=False, ask=False):
    """Say which model should do what with the accounts of this person; write it only when they say so."""
    from . import advice
    have = advice.look(_login()[0] if shutil.which('claude') else False)
    said = advice.advise(have)
    names = [text for yes, text in ((have['claude'], 'Claude Code'), (have['anthropic'], 'Anthropic API key'), (have['openai'], 'OpenAI API key'), (have['codex'], 'Codex')) if yes]
    names += [f'{name} ({len(models)} models)' for name, models in have['servers'].items()]
    print(f'\nYour accounts and servers: {", ".join(names) or "none found"}')
    if said['profile']:
        print('Recommended for you:')
        _table(list(said['profile'].items()), ('role', 'model'))
    for text in (*said['why'], *(f'Note: {n}' for n in said['notes'])):
        print(f'  - {text}')
    only = said['profile'] and set(said['profile'].values()) == {'claude-cli:' + advice.CLAUDE}
    path = settings.config_path() or settings.USER_CONFIG
    if not said['profile'] or only and not apply:
        return 0 if said['profile'] else 1
    if ask and not apply:
        try:
            apply = sys.stdin.isatty() and input('Use it for new projects? [y/N] ').strip().lower() in ('y', 'yes', 's', 'si', 'sí')
        except EOFError:
            apply = False
    if not apply:
        print(f'\nTo use it: aifactory providers --recommend --apply. To write it yourself, in {path}:\n\nprofile = "recommended"\n\n{advice.block(said["profile"])}')
        return 0
    if not path.is_file():
        raise CliError('there is no configuration yet: aifactory init')
    old = path.read_text(encoding='utf-8')
    new = advice.written(old, said['profile'])
    path.with_name(path.name + '.before-recommended').write_text(old, encoding='utf-8')
    path.write_text(new, encoding='utf-8')
    print(f'\nWritten in {path}; the earlier one is beside it. New projects use it. Check it: aifactory providers --test recommended'
          '\nA project that exists changes with: aifactory profile <project> recommended')
    return 0


def providers_(opts):
    from . import profiles, providers
    if opts.recommend or opts.apply:
        return _recommend(opts.apply)
    catalogue = profiles._catalogue()
    if opts.test:
        row = profiles._known(opts.test)
        rows, solve = [], {'key-missing': 'export the variable of its key', 'login-required': 'sign in: start claude once', 'provider-unavailable': 'start the server or check base_url',
                           'model-unavailable': 'check the name of the model', 'quota-exhausted': 'wait for the limit of the provider or use another one'}
        for role in (r for r in profiles.ROLES if r in row):
            member = row[role]
            if role == 'director' or member['provider'] not in providers.known():
                rows.append((role, f'{member["provider"]}:{member["model"]}', 'not tested', 'it is used by Claude Code itself' if role == 'director' else 'this type has no test'))
                continue
            got = providers.test_connection(member['provider'], member['model'])
            rows.append((role, f'{member["provider"]}:{member["model"]}', got['status'], '' if got['status'] == 'ready' else solve.get(got['status'], 'see docs/providers.md')))
        _table(rows, ('role', 'model', 'result', 'what to do'))
        return 0 if all(r[2] in ('ready', 'not tested') for r in rows) and any(r[2] == 'ready' for r in rows) else 1
    _table([(name + (' *' if name == catalogue['default'] else ''), *(f'{row[r]["provider"]}:{row[r]["model"]}' if r in row else '-' for r in profiles.ROLES))
            for name, row in catalogue['profiles'].items()], ('profile', *profiles.ROLES))
    if 'local' in catalogue['profiles'] and 'local' not in settings.PROFILES:
        print('local is an example of the opposite of opus. It works only with a gateway and a Strata server of your own.')
    print('\nProviders:')
    _table([(name, row['type'], (row.get('api_key_env') or providers.default_key(row['type']) or 'no key'),
             'set' if (key := row.get('api_key_env') or providers.default_key(row['type'])) and os.environ.get(key) else '-' if not key else 'NOT SET')
            for name, row in providers.known().items()], ('provider', 'type', 'key from', 'state'))
    limits = ', '.join(f'{k} {v}' for k, v in settings.LIMITS.items() if v)
    print(f'\nLimits: {limits or "none"}. Change them in {settings.config_path() or settings.USER_CONFIG}. Test one: aifactory providers --test <profile>')


def report(opts):
    from . import company, hr
    project = _pick(opts.project)
    data = hr.ensure(project)
    path = company.report(data, project.root, ws=project.workspace(), slug=opts.venture)
    print(path)


def quality(opts):
    from . import quality_report
    if opts.review_brief:
        from . import quality as department
        if opts.all or opts.baseline or opts.out:
            raise CliError('review briefs do not write dashboards or combine projects or baselines')
        return _print(department.fresh_review_brief(_pick(opts.project).workspace(), opts.review_brief,
                                                   opts.spec, opts.criteria, opts.evidence, critical=opts.critical))
    if opts.spec or opts.criteria or opts.evidence or opts.critical:
        raise CliError('review inputs require --review-brief')
    out = Path(opts.out).expanduser().absolute() if opts.out else None
    baseline = Path(opts.baseline).expanduser().absolute() if opts.baseline else None
    if opts.all:
        if opts.project:
            raise CliError('say either a project or --all')
        _home()
        print(quality_report.write_all(settings.HOME, baseline=baseline, out=out))
    else:
        print(quality_report.write(_pick(opts.project).workspace(), baseline=baseline, out=out))


def _installed():
    """What install.sh recorded: {"source", "prefix", "bin"}, or None for a package or a source folder."""
    try:
        row = json.loads((settings.CODE / 'installed.json').read_text())
        return row if settings.CODE.name == 'app' and all(isinstance(row.get(k), str) for k in ('source', 'prefix', 'bin')) else None
    except (OSError, ValueError):
        return None


def update(opts):
    row = _installed()
    if row and '/plugins/cache/' in row['source']:  # Claude Code keeps each version of a plugin in a folder of its own
        raise CliError('this program came with the Claude Code plugin: run claude plugin update ai-venture-factory@ai-venture-factory, open Claude '
                       'Code again and ask it to update the factory. Projects and settings are kept')
    script = Path(row['source']) / 'install.sh' if row else None
    if script is None or not script.is_file():
        raise CliError('the source folder of this installation is not here: download the new release and run its install.sh, or use the package '
                       'manager you installed it with. Projects and settings are kept')
    if (script.parent / '.git').is_dir():
        done = subprocess.run(['git', '-C', str(script.parent), 'pull', '--ff-only'], check=False)
        if done.returncode:
            raise CliError(f'the source folder {script.parent} could not be updated; solve it there and run aifactory update again')
    os.execvp('bash', ['bash', str(script), '--prefix', row['prefix'], '--bin', row['bin'], '--no-init'])


def _own_folders():
    """Exactly what the factory created outside the projects, never a whole folder that could hold something else."""
    from . import toolchains
    run = settings.HOME / 'run'
    return [settings.HOME / 'components' / 'skills-bridge', settings.HOME / 'components' / 'agent-floor',
            *(toolchains.HOME / name for name, tool in toolchains.ADAPTERS.items() if tool.release), run / 'providers', run / 'slots', run / 'strata-generation']


def uninstall(opts):
    row = _installed()
    if row is None:
        raise CliError('installed with a package manager: remove it with the same one (for example pipx uninstall ai-venture-factory)')
    from . import floor, projects
    for office in floor.offices() if settings.HOME.is_dir() else ():
        floor.close_office(projects.open_project(office['project']))
    removed = []
    for path in (*_own_folders(), settings.CODE):
        if path.is_dir() and not path.is_symlink():
            shutil.rmtree(path)
            removed.append(str(path))
    for parent in (settings.HOME / 'components', settings.HOME / 'toolchains', settings.HOME / 'run', settings.CODE.parent):
        try:
            parent.rmdir()  # only when nothing else is in it
        except OSError:
            pass
    launcher = Path(row['bin']) / 'aifactory'
    if launcher.is_file() and 'aifactory.cli' in launcher.read_text(errors='replace'):
        launcher.unlink()
        removed.append(str(launcher))
    print('Removed:\n  ' + '\n  '.join(removed))
    print(f'Kept, delete them yourself if you want: {settings.HOME} (your projects) and {settings.config_path() or settings.USER_CONFIG}')


# --- command line ------------------------------------------------------------------------------------------------

def code_graph(opts):
    from . import code_graph
    return _print(code_graph.run(_pick(opts.project), opts))


def parser():
    parser = argparse.ArgumentParser(prog='aifactory', description=__doc__, allow_abbrev=False, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--version', action='version', version=f'aifactory {VERSION}')
    sub = parser.add_subparsers(dest='command', metavar='command')

    def add(name, run, text, *, project=False):
        q = sub.add_parser(name, help=text, description=text, allow_abbrev=False)
        if project:
            q.add_argument('project', nargs='?', help='id, start of the id or label; optional when there is only one')
        q.set_defaults(run=run)
        return q
    q = add('init', init, 'Write the configuration (kept if it exists) and prepare the projects folder')
    q.add_argument('--home', help='Folder for projects and tools (default ~/ai-venture-factory)')
    q.add_argument('--autonomous', action='store_true', help='Routine work never asks. Your own decision: read the file it writes')
    q = add('doctor', doctor, 'Check this machine: what is needed, what is optional and what is missing')
    q.add_argument('--json', action='store_true')
    q.add_argument('--offline', action='store_true', help='Check platform and isolation without starting a model client or reading login state')
    q = add('setup', setup, 'Install the optional components from their own sources: skills search and the 3D office. It asks first')
    q.add_argument('--yes', action='store_true', help='Do not ask: you accept the two downloads')
    q = add('new', new, 'Create an independent project and open the Director host selected by its profile')
    q.add_argument('idea', nargs='*', help='Your idea in your own words, in any language; you can also say it inside')
    q.add_argument('--name', help='A short name for the project (default: the first words of the idea)')
    q.add_argument('--criteria', metavar='FILE', help='Your own acceptance criteria, one per line: each one becomes an obligatory requirement of the product')
    q.add_argument('--profile')
    q.add_argument('--no-start', action='store_true', help='Only create it')
    add('list', listing, 'List the projects')
    add('resume', resume, 'Open a project again', project=True)
    q = add('office', lambda o: _print(__import__(f'{__package__}.projects', fromlist=['_office'])._office(_pick(o.project), o.close)), 'Open (or --close) the 3D office', project=True)
    q.add_argument('--close', action='store_true')
    q = add('employees', employees, 'Who works in a project, what they did and what is missing', project=True)
    q.add_argument('--json', action='store_true')
    add('departments', departments, 'Departments of a project', project=True)
    q = add('skills', skills, 'Skills of a project and the ones that wait for your decision', project=True)
    q.add_argument('--approve', metavar='SKILL')
    q.add_argument('--approval', help='The approval value shown in the list')
    q = add('code-graph', code_graph, 'Refresh or query a private, optional Graphify code index')
    q.add_argument('project', help='Factory project id')
    q.add_argument('action', choices=['status', 'refresh', 'query'])
    q.add_argument('--engine', help='Separate local graphifyy 0.9.133 package tree')
    q.add_argument('--file', action='append', default=[], help='Explicitly admitted relative source file; repeat to build scope')
    q.add_argument('--term', help='Short local graph query')
    q.add_argument('--budget', type=int, default=600, help='Graphify token budget (1–2000)')
    q = add('providers', providers_, 'Profiles, models, keys and limits')
    q.add_argument('--test', metavar='PROFILE', help='One tiny real request per role; it may cost a few tokens')
    q.add_argument('--recommend', action='store_true', help='Say which model should do what with the accounts and servers that you have')
    q.add_argument('--apply', action='store_true', help='Write that recommendation in your configuration, for new projects')
    q = add('report', report, 'Write the HTML5 report of a project', project=True)
    q.add_argument('--venture')
    q = add('quality', quality, 'Write the HTML5 quality dashboard of a project, or of all of them', project=True)
    q.add_argument('--all', action='store_true', help='Every project in one page')
    q.add_argument('--review-brief', metavar='KIND', help='Prepare a fresh-review packet: requirements, architecture, plan, documentation, or deliverable')
    q.add_argument('--spec', help='Project-relative specification or draft for the review')
    q.add_argument('--criteria', help='Project-relative acceptance criteria for the review')
    q.add_argument('--evidence', action='append', default=[], help='Project-relative supporting evidence; may be repeated')
    q.add_argument('--critical', action='store_true', help='Use the bounded critical-review budget instead of the light budget')
    q.add_argument('--baseline', metavar='FILE', help='An earlier external measurement to show beside the current figures')
    q.add_argument('--out', metavar='FILE', help='Where to write it (default quality.html in the project)')
    q = add('profile', None, 'Show or change the models of a project; accepted work is kept', project=True)
    q.add_argument('profile', nargs='?')
    add('login', None, 'Sign in one project on its own (claude_login = "project")', project=True)
    for name, text in (('approve', 'Approve the build of a venture with the phrase of its report'), ('build', 'Build and test an approved venture'),
                       ('reopen', 'Take back an approval, or ask to correct a plan, before anything is built'),
                       ('accept', 'Accept the delivered version as it is, whatever the quality department thought of it (the verdict stays)'),
                       ('improve', 'One more iteration of a finished build, as often as you want'),
                       ('revert', 'Go back to an earlier version of a build'), ('work', 'Continue the planned work of a venture without a session')):
        q = add(name, None, text)
        q.add_argument('project')
        q.add_argument('slug')
        if name == 'approve':
            q.add_argument('--phrase', required=True)
        if name == 'accept':
            q.add_argument('--note', help='Why; required when the quality department did not consider it ready')
        if name == 'improve':
            q.add_argument('--discard-unknown', action='store_true', help='Give up a correction whose result is unknown and ask again')
        if name == 'revert':
            q.add_argument('--to', metavar='STAGE', help='The version to go back to (default: the venture decides)')
        if name == 'reopen':
            q.add_argument('--reason', required=True, help='What has to change and why, in one sentence')
    q = add('run', None, 'Any inner command of a project: aifactory run <project> venture|company|hr|project_memory ...')
    q.add_argument('project')
    q.add_argument('module', choices=['venture', 'company', 'hr', 'project_memory'])
    q.add_argument('rest', nargs=argparse.REMAINDER)
    add('update', update, 'Update an installation that comes from a source folder; projects and settings are kept')
    add('uninstall', uninstall, 'Remove the program and its tools; projects and settings are kept')
    return parser


def main(argv=None):
    known = parser()
    opts = known.parse_args(argv)
    if opts.command is None:
        known.print_help()
        return 0
    try:
        if os.environ.get('FACTORY_SESSION') and opts.command not in ('doctor', 'list'):
            raise CliError('this command belongs to you, in your own terminal, outside the project session')
        if opts.command in ('profile', 'login'):
            from . import profiles, projects
            if opts.command == 'login' and settings.CLAUDE_LOGIN == 'shared':
                raise CliError('not needed: projects use the login of your own Claude Code (claude_login = "shared"). Sign in there by starting claude')
            if opts.command == 'profile' and opts.project and not opts.profile and opts.project in profiles._catalogue()['profiles']:
                opts.project, opts.profile = None, opts.project  # aifactory profile opus, with a single project
            project = _pick(opts.project)
            if opts.command == 'login':
                spec = projects.login_spec(project)
                os.chdir(spec['cwd'])
                os.execvpe(spec['argv'][0], spec['argv'], projects.session_env(spec))
            if opts.profile:
                if opts.profile == 'local' and 'local' not in settings.PROFILES:
                    print('warning: local works only with a gateway and a Strata server of your own; go back with: aifactory profile '
                          f'{project.id} opus', file=sys.stderr)
                profiles.switch(project.workspace(), opts.profile, 'founder command')
                projects._refresh_office(project)
            return _print({'project': project.id, **profiles.describe(project.workspace())})
        if opts.command == 'approve' or opts.command == 'run' and opts.module == 'venture' and 'approve' in opts.rest:
            from . import projects
            projects.require_terminal('Approving a build')
        if opts.command == 'accept' or opts.command == 'run' and opts.module == 'venture' and 'accept' in opts.rest:
            from . import projects
            projects.require_terminal('Accepting a build')
        if opts.command in ('approve', 'accept', 'build', 'reopen', 'improve', 'revert', 'work'):
            action = {'work': 'run'}.get(opts.command, opts.command)
            project = _pick(opts.project)
            _enter(project, 'venture', [action, _venture(project, opts.slug), *(['--phrase', opts.phrase] if opts.command == 'approve' else ['--reason', opts.reason] if opts.command == 'reopen' else ['--discard-unknown'] if opts.command == 'improve' and opts.discard_unknown else ['--to', opts.to] if opts.command == 'revert' and opts.to else ['--note', opts.note] if opts.command == 'accept' and opts.note else [])])
        if opts.command == 'run':
            _enter(_pick(opts.project), opts.module, [a for a in opts.rest if a != '--'])
        return opts.run(opts) or 0
    except KeyboardInterrupt:
        print('\naifactory: stopped. Finished work is kept; repeat the command to continue, or to see what it needs from you', file=sys.stderr)
        return 130
    except PermissionError as error:
        print(f'aifactory: this user cannot write in {error.filename or settings.HOME}. Correct its permissions, or "home" in '
              f'{settings.config_path() or settings.USER_CONFIG}', file=sys.stderr)
        return 2
    except (ValueError, OSError) as error:
        print(f'aifactory: {error}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
