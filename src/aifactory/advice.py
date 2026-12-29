"""Which model should do what, from the accounts that this person already has. It looks whether an account exists, never at its key,
asks only servers of this machine or of the configuration for the names of their models, and changes nothing by itself."""
import json
import os
import re
import shutil
import tomllib
import urllib.error
import urllib.request

from . import providers, settings

CLAUDE, GPT = 'claude-opus-5-6', 'gpt-6.2-sol'
LOCAL = {'ollama': ('ollama', 'http://127.0.0.1:11434'), 'lmstudio': ('openai-compatible', 'http://127.0.0.1:1234/v1')}
MODEST = 20  # below this, a page was well formed but the evaluator did not accept it
SMALL = 7  # thousand million parameters: below this, drafts were refused in our tests for not following the format
BEGIN, END = '# --- recommended by aifactory: start', '# --- recommended by aifactory: end'
_CLOUD = re.compile(r'(?:gpt|claude|gemini|o\d)[-.]', re.I)
_NO_TEXT = re.compile(r'embed|whisper|tts|rerank|image|moderation', re.I)


def _models(kind, address, key=None):
    """Names of the models of one server, or None when it does not answer."""
    try:
        request = urllib.request.Request(address.rstrip('/') + ('/api/tags' if kind == 'ollama' else '/models'), headers={'Authorization': f'Bearer {key}'} if key else {})
        with urllib.request.urlopen(request, timeout=2) as reply:
            data = json.loads(reply.read(1_000_000))
        rows = data['models'] if kind == 'ollama' else data['data']
        return [str(row['name' if kind == 'ollama' else 'id']) for row in rows if not _NO_TEXT.search(str(row['name' if kind == 'ollama' else 'id']))]
    except (OSError, ValueError, KeyError, TypeError):
        return None


def look(login, *, models=_models, environ=None, which=shutil.which):
    """What this person has. `login` says if Claude Code is signed in."""
    environ = os.environ if environ is None else environ
    servers = {}
    for name, row in providers.known().items():
        address = row.get('base_url')
        if row['type'] in ('openai-compatible', 'ollama') and address:
            servers[name] = models(row['type'], address, environ.get(row.get('api_key_env') or ''))
    for name, (kind, address) in LOCAL.items():
        if name not in servers and all(row.get('base_url') != address for row in providers.known().values()):
            servers[name] = models(kind, address)
    return {'claude': bool(login), 'anthropic': bool(environ.get('ANTHROPIC_API_KEY')), 'openai': bool(environ.get('OPENAI_API_KEY')),
            'codex': bool(which('codex')), 'servers': {name: found for name, found in servers.items() if found}}


def _size(model):
    sizes = [float(n) for n in re.findall(r'(\d+(?:\.\d+)?)b(?![a-z0-9])', model.lower())]
    return max(sizes, default=None)


def _pick(servers, cloud):
    """The best `server:model` of one kind: made for code first, then the largest. A size that is too small, or that the name does not say, goes last."""
    rows = [(name, model) for name, models in servers.items() for model in models if bool(_CLOUD.match(model)) == cloud]
    rows.sort(key=lambda row: ((_size(row[1]) or 0) >= SMALL, bool(re.search(r'code|coder', row[1], re.I)), _size(row[1]) or 0), reverse=True)
    return rows[0] if rows else None


def advise(have):
    """{'profile': role -> provider:model or None, 'why': [...], 'notes': [...]}"""
    local, own = _pick(have['servers'], False), _pick(have['servers'], True)
    claude = f'claude-cli:{CLAUDE}' if have['claude'] else f'anthropic:{CLAUDE}' if have['anthropic'] else None
    gpt = f'openai:{GPT}' if have['openai'] else ':'.join(own) if own else None
    notes = []
    if local and _size(local[1]) is not None and _size(local[1]) < SMALL:
        notes.append(f'{local[1]} is too small to work here: models of less than {SMALL}B often break the format.')
        local = None
    if have['codex'] and not gpt:
        notes.append('You have Codex. A ChatGPT subscription cannot pay for the employees: GPT needs OPENAI_API_KEY, or a server of yours that offers it.')
    if claude is None:
        notes.append('The Director works in Claude Code: sign in there (run claude) or export ANTHROPIC_API_KEY, and ask again.')
        return {'profile': None, 'why': [], 'notes': notes}
    profile = {'director': claude, 'worker': claude, 'evaluator': claude}
    why = ['Claude directs and judges: a wrong decision or a soft judge costs more than any draft, and it can see the pictures.']
    if gpt:
        profile['worker'] = gpt
        why.append(f'{gpt} writes the drafts{"" if local else " and the code"}, and Claude judges them: two different models do not share their mistakes.')
    if local:
        profile['coder'], profile['fallback'] = ':'.join(local), profile['worker']
        why.append(f'{local[1]} writes the code, the longest part of the work: it is yours, so it costs nothing per use.')
        why.append(f'If your server is off, {profile["fallback"]} writes the code. Delete fallback to wait instead.')
        if _size(local[1]) is not None and _size(local[1]) < MODEST:
            notes.append(f'{local[1]} is modest for this: a 7B model wrote a page that worked, and the evaluator did not accept it. Try one sample before a whole product.')
        if _size(local[1]) is None:
            notes.append(f'The name {local[1]} does not say its size: with less than {SMALL}B, expect refused files.')
    if not gpt and not local:
        why.append('It is your only account, so it also writes. This is how the program comes.')
        notes.append('To spend less, add a second account for the writing: OPENAI_API_KEY, or a local model such as a Qwen for code in Ollama or LM Studio.')
    paid = [name for name in dict.fromkeys(value.split(':')[0] for value in profile.values()) if name in ('openai', 'anthropic')]
    if paid:
        notes.append(f'{" and ".join(paid)}: you pay for each use. Set tokens_per_project in [limits].')
    return {'profile': profile, 'why': why, 'notes': notes}


def block(profile):
    """The tables of the configuration. No key is ever written."""
    lines = [BEGIN, '[profiles.recommended]', *(f'{role} = {json.dumps(value)}' for role, value in profile.items())]
    if any(value.startswith('lmstudio:') for value in profile.values()) and 'lmstudio' not in settings.PROVIDERS:
        lines += ['', '[providers.lmstudio]', 'type = "openai-compatible"', f'base_url = "{LOCAL["lmstudio"][1]}"', 'context = 32768   # the context that the model has in LM Studio; with 65536 or more it may write larger files']
    return '\n'.join([*lines, END])


def written(text, profile):
    """The configuration with this profile as the default one, checked. Everything else stays as it was."""
    text = re.sub(rf'\n*{re.escape(BEGIN)}.*?{re.escape(END)}\n?', '\n', text, flags=re.S)
    before = tomllib.loads(text)
    head = re.search(r'^\s*\[', text, re.M)
    top, tables = (text[:head.start()], text[head.start():]) if head else (text, '')
    top = re.sub(r'^profile\s*=.*\n?', '', top, flags=re.M).rstrip('\n')
    new = f'{top}\n\nprofile = "recommended"\n\n{tables.rstrip()}\n\n{block(profile)}\n'.replace('\n\n\n', '\n\n')
    after = tomllib.loads(new)
    kept = {k: v for k, v in after.items() if k != 'profile'}
    kept['profiles'] = {k: v for k, v in after['profiles'].items() if k != 'recommended'}
    if 'lmstudio' not in before.get('providers', {}):
        kept['providers'] = {k: v for k, v in after.get('providers', {}).items() if k != 'lmstudio'}
    if {k: v for k, v in kept.items() if v} != {k: v for k, v in before.items() if k != 'profile' and v}:
        raise ValueError('the configuration could not be changed safely: copy the lines above by hand')
    return new
