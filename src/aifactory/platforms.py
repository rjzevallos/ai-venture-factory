"""Which software, language, engine and platform a product deserves: weighted, explained and checked against this machine.

The Director writes options and reasons; Python adds what it can prove (what is installed, installable or blocked here),
excludes hard constraints and ranks. The decision comes before the team, because it decides which specialists are needed.
The factory's own language never counts as a reason, and neither does what is easiest for the agent to write.
"""

from datetime import datetime, timezone
import json
import re

from . import deliverables, toolchains, venture
from .authorization import contains_secret
from .checkpoints import _encode, _locked_directory, _replace_private_record, _unique
from .reporting.validator import read_regular

CRITERIA = {'destination': 'runs or is used where the customer needs it', 'export': 'produces the final file or program',
            'fidelity': 'quality it can reach', 'iteration': 'how fast it is to try and correct', 'performance': 'speed and size of the result',
            'integration': 'works with the other tools and data', 'maintenance': 'future changes and community', 'licence': 'conditions of use',
            'budget': 'cost', 'machine': 'works on this computer'}
# Types an agent reaches for by habit. An option list with nothing else has to say why nothing else was considered.
_HABIT = frozenset({'web/html-app', 'code/python-module', 'code/python-tests', 'code/js-module', 'code/js-tests', 'doc/markdown',
                    'data/json', 'data/csv', 'image/svg'})
_KEY = re.compile(r'[a-z][a-z0-9-]{0,47}\Z')


class PlatformError(ValueError):
    pass


def rank(weights, options):
    """Pure weighted ranking. Scores are whole numbers 0-5; a blocked option is never recommended, whatever its score."""
    if (not isinstance(weights, dict) or not weights or not all(isinstance(k, str) and _KEY.fullmatch(k) and type(v) in (int, float)
                                                                and 0 < v <= 100 for k, v in weights.items())):
        raise PlatformError('weights: write a positive number per criterion')
    ids = [o.get('id') for o in options]
    if not ids or len(set(ids)) != len(ids) or not all(isinstance(i, str) and _KEY.fullmatch(i) for i in ids):
        raise PlatformError('options: each one needs a unique id')
    total, rows = sum(weights.values()), []
    for option in options:
        scores = option.get('scores')
        if (not isinstance(scores, dict) or any(type(scores.get(k)) is not int or not 0 <= scores[k] <= 5 for k in weights)
                or not isinstance(option.get('proof'), str) or not option['proof'].strip() or not isinstance(option.get('blockers'), list)):
            raise PlatformError(f'option {option["id"]}: needs a 0-5 score for {", ".join(weights)}, a proof and its blockers (or [])')
        rows.append({**option, 'score': round(sum(weights[k] * scores[k] for k in weights) / total, 3)})
    rows.sort(key=lambda o: (-o['score'], o['id']))
    return {'ranked': rows, 'recommended': next((o['id'] for o in rows if not o['blockers']), None)}


def _text(value, label, high=300, low=3):
    text = ' '.join(value.split()) if isinstance(value, str) else ''
    if not low <= len(text.encode()) <= high or not text.isprintable() or contains_secret(text):
        raise PlatformError(f'{label}: write {low}-{high} bytes of plain text')
    return text


def _path(project):
    return project.path('hr', 'platforms')


_OPTION = {'id', 'name', 'scores', 'proof'}
_OPTION_MORE = {'tool', 'language', 'types', 'blockers', 'cost', 'risks'}


def decide(project, subject, raw):
    """Record one decision. `subject` is a venture slug or a short name; asking about a platform starts no venture."""
    if not isinstance(subject, str) or not _KEY.fullmatch(subject):
        raise PlatformError('subject: write the venture slug or a short lower-case name')
    needed, more = {'product', 'destination', 'weights', 'options'}, {'why_only_one', 'why_nothing_native', 'small_test'}
    if not isinstance(raw, dict) or not needed <= set(raw) <= needed | more:
        raise PlatformError(f'a decision needs {", ".join(sorted(needed))} and accepts {", ".join(sorted(more))}')
    if not isinstance(raw['options'], list) or not 1 <= len(raw['options']) <= 6 or not all(isinstance(o, dict) for o in raw['options']):
        raise PlatformError('options: compare 2-6 real options')
    options = []
    for option in raw['options']:
        if not _OPTION <= set(option) <= _OPTION | _OPTION_MORE:
            raise PlatformError(f'each option needs {", ".join(sorted(_OPTION))} and accepts {", ".join(sorted(_OPTION_MORE))}')
        name, types = _text(option['name'], 'option.name', 80, 2), option.get('types') or []
        if not isinstance(types, list) or not set(map(str, types)) <= set(deliverables.TYPES):
            raise PlatformError(f'{name}: types are known deliverable types ({", ".join(deliverables.TYPES)}), or [] when the factory cannot make them')
        blockers = [_text(b, f'{name}: blocker', 200) for b in option.get('blockers') or []]
        state = None
        if option.get('tool') is not None:
            state = toolchains.status(option['tool'])
            detail = '; '.join(r['detail'] for r in state['found'] if r['detail'])
            if state['state'] in (toolchains.BLOCKED, toolchains.ABSENT):
                blockers.append(f'{state["name"]} is {state["state"]} on this machine' + (f': {detail}' if detail else ''))
        if not types:
            blockers.append('the factory has no deliverable type nor adapter for it yet')
        options.append({'id': option['id'], 'name': name, 'tool': option.get('tool'), 'language': _text(option.get('language') or 'none', 'language', 80, 2),
                        'types': types, 'scores': option['scores'], 'proof': _text(option['proof'], f'{name}: proof', 500), 'blockers': blockers,
                        'cost': _text(option.get('cost') or (state or {}).get('cost') or 'free', 'cost', 160, 2),
                        'risks': [_text(r, f'{name}: risk', 200) for r in option.get('risks') or []][:5],
                        'detected': state and {'state': state['state'], 'licence': state['licence'], 'official': state['official'],
                                               'found': [{k: r[k] for k in ('scope', 'state', 'version', 'detail')} for r in state['found']]}})
    if len(options) < 2 and not raw.get('why_only_one'):
        raise PlatformError('compare at least two options, or explain the real constraint in why_only_one')
    if all(set(o['types']) <= _HABIT for o in options) and not raw.get('why_nothing_native'):
        raise PlatformError('every option is a web page, a script or a document. Include the tool that a professional of this craft would use for this '
                            'destination, or explain in why_nothing_native why the customer is better served without it')
    ranked = rank(raw['weights'], options)
    chosen = next((o for o in ranked['ranked'] if o['id'] == ranked['recommended']), None)
    record = {'version': 1, 'project': project.id, 'subject': subject, 'at': datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
              'product': _text(raw['product'], 'product', 400), 'destination': _text(raw['destination'], 'destination', 200), 'weights': raw['weights'],
              'machine': toolchains.machine(), **ranked, 'chosen': chosen and chosen['id'],
              **{k: _text(raw[k], k, 400) for k in more if raw.get(k)}}
    if chosen and chosen['tool'] and chosen['detected']['state'] == toolchains.INSTALLABLE:
        try:  # chosen for this product, free and from its official source
            record['installed'] = toolchains.ensure(chosen['tool'])
        except toolchains.ToolError as error:
            record['installed'] = [{'tool': chosen['tool'], 'state': 'failed', 'reason': str(error)}]
    with _locked_directory(_path(project), exclusive=True, create=True) as fd:
        _replace_private_record(fd, f'{subject}.json', _encode(record))
    return record


def load(project, subject):
    try:
        record = json.loads(read_regular(_path(project) / f'{subject}.json', 500_000), object_pairs_hook=_unique)
        return record if record.get('project') == project.id else None
    except (OSError, ValueError):
        return None


def listing(project):
    folder = _path(project)
    return [r for r in (load(project, p.stem) for p in sorted(folder.glob('*.json'))) if r] if folder.is_dir() else []


def require(project, slug, proposal):
    """A team is only proposed after the technology is chosen, and it has to make what was chosen."""
    record = load(project, slug)
    if record is None:
        raise venture.VentureError(f'choose the technology first: company_hr with action platform and subject {slug} (./factory hr guide explains it). '
                                   'The specialists depend on it')
    chosen = next((o for o in record['ranked'] if o['id'] == record['chosen']), None)
    if chosen is None:
        raise venture.VentureError('every option of the platform decision is blocked: tell the founder which blocker they can remove, or add a viable option')
    made = {d.get('type') for d in proposal.get('deliverables', []) if isinstance(d, dict)} if isinstance(proposal, dict) else set()
    main = set(chosen['types']) - {'doc/markdown', 'data/json', 'data/csv', 'image/svg'} or set(chosen['types'])
    if made and not made & main:
        raise venture.VentureError(f'the decision for {slug} is {chosen["name"]}, but no deliverable is of its types ({", ".join(sorted(main))}). '
                                   'Propose its real files, or change the decision with new evidence')
    return record
