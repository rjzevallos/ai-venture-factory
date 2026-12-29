"""Where everything lives and what the person who installed the factory chose. Read once, changed by nobody else.

Order: the file named in AIFACTORY_CONFIG, then config/local.toml of a source checkout, then
~/.config/ai-venture-factory/config.toml. Without any of them the defaults below work. The environment variable
AIFACTORY_HOME wins over the file. Projects can never change these values: they only live in the user's own configuration.
"""

import os
from pathlib import Path
import platform
import re
import sys
import tomllib

CODE = Path(__file__).resolve().parents[1]  # what has to be on sys.path
_PACKAGED = Path(__file__).resolve().parent / '_data'
_CHECKOUT = CODE.parent if CODE.name == 'src' else CODE
DATA = _PACKAGED if _PACKAGED.is_dir() else _CHECKOUT  # read-only resources: registry, commands, probes and scripts
PYTHON = os.path.realpath(sys.executable or '/usr/bin/python3')
USER_CONFIG = Path.home() / '.config' / 'ai-venture-factory' / 'config.toml'
_NAME = re.compile(r'[a-z][a-z0-9-]{0,31}\Z')
_ENV = re.compile(r'[A-Z][A-Z0-9_]{1,63}\Z')
_KEYS = {'home', 'autonomy', 'claude_login', 'profile', 'components', 'providers', 'profiles', 'limits', 'research', 'quality'}


class SettingsError(ValueError):
    pass


def config_path():
    """The configuration file in use, or None."""
    chosen = os.environ.get('AIFACTORY_CONFIG')
    if chosen:
        return Path(chosen).expanduser()
    return next((p for p in (_CHECKOUT / 'config' / 'local.toml', USER_CONFIG) if p.is_file()), None)


def _load():
    path = config_path()
    if path is None or not path.exists():  # a file that is named but not written yet means the defaults: `init` writes it
        return {}
    try:
        data = tomllib.loads(path.read_text(encoding='utf-8'))
    except (OSError, UnicodeError, tomllib.TOMLDecodeError) as error:
        raise SettingsError(f'{path} cannot be read: {error}') from None
    unknown = sorted(set(data) - _KEYS)
    if unknown:
        raise SettingsError(f'{path}: unknown settings {", ".join(unknown)}; known: {", ".join(sorted(_KEYS))}')
    return data


def _choice(data, key, options):
    value = data.get(key, options[0])
    if value not in options:
        raise SettingsError(f'{key} must be one of {", ".join(options)}')
    return value


def _path(value, base=None):
    path = Path(str(value)).expanduser()
    return path if path.is_absolute() else (base or Path.home()) / path


def _limits(data):
    raw = data.get('limits', {})
    known = {'tokens_per_project': 0, 'generations_per_project': 0, 'concurrency': 0}
    if not isinstance(raw, dict) or set(raw) - set(known) or any(type(v) is not int or v < 0 for v in raw.values()):
        raise SettingsError(f'limits accepts whole numbers for {", ".join(known)}; 0 means no limit')
    return {**known, **raw}


def _quality(data, key, default, low, high):
    raw = data.get('quality', {})
    value = raw.get(key, default) if isinstance(raw, dict) else None
    if not isinstance(raw, dict) or set(raw) - {'target', 'iterations', 'per_improve', 'files_per_iteration'} or type(value) is not int or not low <= value <= high:
        raise SettingsError(f'quality accepts target (3 to 5), iterations (0 to 10), per_improve (1 to 10) and files_per_iteration (1 to 12), whole numbers; check {key}')
    return value


def _quality_target(data):
    """[quality] target = 4: the score every applicable dimension has to reach for a product to be accepted. 3 is the floor."""
    return _quality(data, 'target', 4, 3, 5)


def _providers(data):
    raw = data.get('providers', {})
    if not isinstance(raw, dict):
        raise SettingsError('providers must be tables: [providers.<name>]')
    for name, row in raw.items():
        if not _NAME.fullmatch(name) or not isinstance(row, dict) or not isinstance(row.get('type'), str):
            raise SettingsError(f'providers.{name}: use a lower-case name and a type')
        key = row.get('api_key_env')
        if any(re.search(r'key|token|secret|password', field) for field in row if field != 'api_key_env'):
            raise SettingsError(f'providers.{name}: never write a key here; name its environment variable in api_key_env')
        if key is not None and (not isinstance(key, str) or not _ENV.fullmatch(key)):
            raise SettingsError(f'providers.{name}: api_key_env is the NAME of an environment variable, never the key itself')
        if row['type'] == 'openai-compatible' and not row.get('base_url'):
            raise SettingsError(f'providers.{name}: write its base_url, for example "http://127.0.0.1:1234/v1"')
    return raw


CONFIG = _load()
HOME = _path(os.environ.get('AIFACTORY_HOME') or CONFIG.get('home') or '~/ai-venture-factory')
_COMPONENTS = CONFIG.get('components', {})
BRIDGE = _path(_COMPONENTS['skills_bridge'], _CHECKOUT) if 'skills_bridge' in _COMPONENTS else HOME / 'components' / 'skills-bridge'
OFFICE = _path(_COMPONENTS['office'], _CHECKOUT) if 'office' in _COMPONENTS else HOME / 'components' / 'agent-floor'
AUTONOMY = _choice(CONFIG, 'autonomy', ('ask', 'autonomous'))  # autonomous is always the user's own decision
CLAUDE_LOGIN = _choice(CONFIG, 'claude_login', ('shared', 'project'))
LIMITS = _limits(CONFIG)
QUALITY_TARGET = _quality_target(CONFIG)
QUALITY_ITERATIONS = _quality(CONFIG, 'iterations', 3, 0, 10)  # how often a product is improved by itself; 0 turns it off
QUALITY_PER_IMPROVE = _quality(CONFIG, 'per_improve', 1, 1, 10)  # iterations that one `improve` of the founder runs
QUALITY_FILES = _quality(CONFIG, 'files_per_iteration', 2, 1, 12)  # files of one iteration once nothing obligatory is open
PROVIDERS = _providers(CONFIG)
PROFILES = CONFIG.get('profiles', {})
PROFILE = CONFIG.get('profile')
RESEARCH = CONFIG.get('research', {})


def coding_guidance():
    """Read the instruction block from the installed, not the project-writable, skill."""
    source = DATA / 'skills' / 'ponytail' / 'SKILL.md'
    text = source.read_text(encoding='utf-8')
    return '# Ponytail (full)' + text.split('\n# Ponytail (full)', 1)[1].split('\n## Inputs', 1)[0].rstrip()


def start(module, *args):
    """argv that runs `main` of one module of this package with an isolated interpreter, wherever the package is."""
    package = __name__.rpartition('.')[0]
    code = f'import sys; sys.path.insert(0, {str(CODE)!r}); from {package} import {module}; {module}.main()'
    return [PYTHON, '-I', '-S', '-B', '-c', code, *args]


def key_names():
    """Environment variables that hold the user's provider keys: the only ones passed on to the employees' process."""
    from . import providers
    return sorted({row.get('api_key_env') or providers.default_key(row['type']) for row in PROVIDERS.values()} - {None})


def supported():
    """None when this system can run the factory, else why not. Only what the code really needs is asked."""
    if platform.system() != 'Linux':
        return (f'{platform.system()} is not supported by the runtime: it needs Linux process and file locking interfaces. '
                'On Windows use WSL2. The standalone skills work on any system')
    if sys.version_info < (3, 11):
        return f'Python 3.11 or later is needed, this is {platform.python_version()}'
    return None
