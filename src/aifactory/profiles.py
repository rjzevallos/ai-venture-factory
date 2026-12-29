"""Model profile of one project: who directs and which worker writes. Checkpoints and validators are common."""

from datetime import datetime, timezone
import json
import os

from . import providers, settings
from .adapters import strata
from .authorization import contains_secret
from .checkpoints import _encode, _locked_directory, _replace_private_record, _unique
from .core import LocalFailure
from .reporting.validator import read_regular

CONFIG = settings.DATA / 'config' / 'profiles.json'
LEGACY = 'local'  # projects older than profiles keep the small local worker
_FILE = 'profile.json'
_HISTORY = 50
ROLES = ('director', 'head', 'worker', 'coder', 'evaluator', 'fallback')
# Director transports are not employee providers. Existing Claude hosts keep their transport choices.
CODEX_DIRECTOR = 'codex-cli'
DIRECTORS = {'claude-subscription', 'claude-cli', 'anthropic', 'gateway', 'gateway', CODEX_DIRECTOR}


class ProfileError(ValueError):
    pass


class StrataWorker:
    provider, model = 'strata-local', strata.MODEL
    vision = False
    file_limit, prompt_limit = 6_000, None  # bytes; the prompt is bounded by each task's context budget

    def marker(self, workspace):
        return strata._SHARED_ROOT / 'in-flight'

    def settle(self, workspace):
        """The shared Strata marker carries no process identity; it is never cleared here."""

    def chat(self, workspace, prompt, budget, *, system=None, images=()):
        """The Strata prompt contract has one fixed system text, already counted in its context margin."""
        if images:
            raise LocalFailure('vision-unavailable')
        return strata.StrataAdapter(timeout=120)._chat(workspace, prompt, budget)


_FIXED = {StrataWorker.provider: StrataWorker}


def _member(value, role):
    """`provider:model` or {"provider","model"} -> the second form."""
    if isinstance(value, str) and ':' in value:
        provider, model = value.split(':', 1)
        value = {'provider': provider, 'model': model}
    if not isinstance(value, dict) or value.keys() != {'provider', 'model'} or not all(isinstance(v, str) and v for v in value.values()):
        raise ValueError(f'{role}: write provider:model')
    return value


def _catalogue():
    """Profiles that come with the factory plus the ones of the user's configuration, all checked."""
    try:
        data = json.loads(read_regular(CONFIG, 16_000), object_pairs_hook=_unique)
        if data['version'] != 1:
            raise ValueError('version')
        profiles = {name: dict(row) for name, row in {**data['profiles'], **settings.PROFILES}.items()}
        default = settings.PROFILE or data['default']
        for name, row in profiles.items():
            if not {'director', 'worker'} <= row.keys() <= set(ROLES):
                raise ValueError(f'profile {name}: it needs director and worker, and accepts {", ".join(ROLES[1:])}')
            for role in row:
                row[role] = _member(row[role], f'profile {name}, {role}')
                if role == 'director':
                    if row[role]['provider'] not in DIRECTORS:
                        raise ValueError(f'profile {name}: the Director requires a supported host provider: {", ".join(sorted(DIRECTORS))}')
                else:
                    _build(row[role])
        if default not in profiles:
            raise ValueError(f'the default profile {default} does not exist')
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError) as error:
        where = settings.config_path() if settings.PROFILES or settings.PROFILE else CONFIG
        raise ProfileError(f'{where}: the profiles are not valid ({error})') from None
    return {'version': 1, 'default': default, 'profiles': profiles}


def _build(member):
    fixed = _FIXED.get(member['provider'])
    if fixed is not None and member['provider'] not in settings.PROVIDERS:
        if fixed.model != member['model']:
            raise ValueError('unsupported worker model')
        return fixed()
    return providers.build(member['provider'], member['model'])


def _known(name):
    profiles = _catalogue()['profiles']
    if not isinstance(name, str) or name not in profiles:
        raise ProfileError(f'unknown profile {name}; use one of {sorted(profiles)}, for example: aifactory profile <project> {sorted(profiles)[-1]}')
    return profiles[name]


def _state(ws):
    """None when the project never chose a profile. A damaged file is refused, never read as a default."""
    try:
        state = json.loads(read_regular(ws.root / _FILE, 64_000), object_pairs_hook=_unique)
    except FileNotFoundError:
        return None
    except (OSError, ValueError, RecursionError):
        raise ProfileError('profile.json is not readable') from None
    if (not isinstance(state, dict) or state.keys() != {'active', 'history'} or not isinstance(state['history'], list)
            or not 1 <= len(state['history']) <= _HISTORY
            or any(not isinstance(row, dict) or row.keys() != {'profile', 'at', 'reason'} for row in state['history'])
            or state['history'][-1]['profile'] != state['active']):
        raise ProfileError('profile.json is not valid')
    return state  # its profile may have been removed from the configuration since: whoever uses it says so


def active(ws):
    state = _state(ws)
    return LEGACY if state is None else state['active']


def _store(ws, name, reason, *, fresh):
    _known(name)
    if (not isinstance(reason, str) or not reason.strip() or len(reason.encode()) > 200 or not reason.isprintable()
            or contains_secret(reason)):
        raise ProfileError('the reason must be one short line without credentials')
    if not (ws.root / 'project.json').is_file():
        raise ProfileError('only a project has a profile; the factory repository stays on the local one')
    with _locked_directory(ws.root, exclusive=True) as fd:
        state = _state(ws)
        if fresh and state is not None:
            raise ProfileError('the project already has a profile; switch it instead')
        previous = LEGACY if state is None else state['active']
        if fresh or previous != name:
            row = {'profile': name, 'at': datetime.now(timezone.utc).replace(microsecond=0).isoformat(), 'reason': reason}
            history = [*(state['history'] if state else []), row][-_HISTORY:]
            _replace_private_record(fd, _FILE, _encode({'active': name, 'history': history}))
    return {**describe(ws), 'previous': previous}


def initialise(ws, name):
    return _store(ws, name, 'project created', fresh=True)


def switch(ws, name, reason):
    """Affects the next dispatch only: accepted work, receipts and uncertain attempts are not touched."""
    return _store(ws, name, reason, fresh=False)


def describe(ws):
    name = active(ws)
    row = _known(name)
    return {'active': name, **{role: dict(row[role]) for role in ROLES if role in row}}


def require_codex_swift(profile):
    """This native host admits only the fixed local worker, with no silent replacement or fallback."""
    swift = {'provider': 'strata-local', 'model': StrataWorker.model}
    if (profile['director']['provider'] != CODEX_DIRECTOR or 'fallback' in profile or 'strata-local' in settings.PROVIDERS
            or any(profile.get(role, profile['worker']) != swift for role in ('worker', 'coder', 'head', 'evaluator'))):
        raise ProfileError('the Codex Director requires the fixed local Strata Swift worker, with no fallback or override')


def room(ws):
    """Bytes of prompt that whoever writes files accepts, drafts and programs alike; 0 for the small local worker."""
    return min(worker(ws, role=role).prompt_limit or 0 for role in ('worker', 'coder'))


def worker(ws, name=None, role='worker'):
    """Who does the work of one role. Pass the profile name already read, so one label and one model always go together.
    A role that the profile leaves out is done by its workers."""
    row = _known(active(ws) if name is None else name)
    bound = os.environ.get('FACTORY_CODEX_DIRECTOR')
    if bound:
        if ws.root.name != bound:
            raise ProfileError('the Codex Director is bound to another project')
        require_codex_swift(row)
    first = _build(row.get(role) or row['worker'])
    # Nobody stands in for the one who judges, and nobody for themselves.
    second = _build(row['fallback']) if 'fallback' in row and role in ('worker', 'coder') and row['fallback'] != (row.get(role) or row['worker']) else None
    limits = settings.LIMITS if any(settings.LIMITS.values()) else None
    return providers.Managed(first, second, limits) if second or limits else first
