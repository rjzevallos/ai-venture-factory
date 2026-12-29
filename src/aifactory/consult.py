"""One question to one employee outside a workflow (reviewing skills, judging a sample), with a receipt.

The worker is the one of the active profile and still has no tools. The question is recorded before it is sent; an answer
is stored and returned again for the same question, and a question whose outcome is unknown is never sent twice by itself.
"""

from datetime import datetime, timezone
from hashlib import sha256
import json

from . import profiles, settings
from .core import REFUSALS, LocalFailure
from .checkpoints import _encode, _locked_directory, _replace_private_record, _unique
from .reporting.validator import read_regular

_FILE, _KEPT, _BYTES = 'consultations.json', 200, 1_000_000
_ANSWER = 60_000
# Certain: nothing was generated, so asking again repeats nothing.
_NOT_SENT = REFUSALS | {'local-unavailable', 'local-model-unavailable', 'vision-unavailable'}


class ConsultError(ValueError):
    """`reason` is a code of the worker; `sent` says whether something may have been generated."""

    def __init__(self, reason, sent):
        super().__init__({'quota-exhausted': 'the subscription limit was reached; ask again after it resets or change the profile',
                          'login-required': 'the employees have no Claude login: aifactory login',
                          'vision-unavailable': 'the model of this role cannot look at pictures',
                          'key-missing': 'the environment variable with the key of the provider is not set',
                          'budget-exhausted': 'the project reached the limit set in the configuration',
                          'provider-unavailable': 'the provider did not accept the request; try again later'}.get(
            reason, f'the employee gave no usable answer ({reason})' + (
                '; its result is unknown, so it is not repeated by itself' if sent else '')))
        self.reason, self.sent = reason, sent


def _load(ws):
    try:
        rows = json.loads(read_regular(ws.root / 'hr' / 'consult' / _FILE, _BYTES), object_pairs_hook=_unique)
        if not isinstance(rows, list) or not all(isinstance(r, dict) and isinstance(r.get('id'), str) for r in rows):
            raise ValueError
        return rows
    except FileNotFoundError:
        return []
    except ValueError:
        raise ConsultError('consultations.json is not readable', False) from None


def listing(ws):
    """Receipts of every consultation of this project: who, for what, which model, which skills and measured usage."""
    return _load(ws)


def ask(ws, employee, purpose, prompt, *, role, skills=(), images=(), subject='', budget=2048, worker=None, again=False, member='worker'):
    """(answer text, receipt). `skills` are the [id, version, sha256] whose text is inside the prompt."""
    profile = profiles.active(ws)
    worker = worker or profiles.worker(ws, profile, member)
    digest = sha256(_encode([purpose, prompt, [sha256(i).hexdigest() for i in images], worker.model])).hexdigest()
    ident = digest[:24]
    folder = ws.root / 'hr' / 'consult'  # its own lock: the staff ledger stays usable meanwhile
    with _locked_directory(folder, exclusive=True, create=True) as fd:
        rows = _load(ws)
        row = next((r for r in rows if r['id'] == ident), None)
        if row and row['outcome'] == 'answered':
            answer = json.loads(read_regular(folder / f'answer-{ident}.json', 4 * _ANSWER))['text']
            if sha256(answer.encode()).hexdigest() == row['answer_sha256']:
                return answer, row
        if row and row['outcome'] in ('claimed', 'unknown') and not again:
            raise ConsultError(row.get('reason') or 'interrupted', True)
        rows = [r for r in rows if r['id'] != ident]
        row = {'id': ident, 'at': datetime.now(timezone.utc).replace(microsecond=0).isoformat(), 'purpose': purpose, 'subject': subject,
               'employee': employee, 'profile': profile, 'model': worker.model, 'prompt_sha256': digest, 'images': len(images),
               'skills': [list(s) for s in skills], 'outcome': 'claimed'}

        def store():
            _replace_private_record(fd, _FILE, _encode([*rows, row][-_KEPT:]))
        store()  # a crash after this line leaves an unknown outcome, never a second question
        result = None
        try:
            result = worker.chat(ws, settings.coding_guidance() + '\n\n' + prompt, budget, system=role, **({'images': images} if images else {}))
            reason, answer, metrics = result.status, result.proposal_json, result.metrics
        except LocalFailure as error:
            reason, answer, metrics = error.status, None, None
        if metrics:
            row['metrics'] = metrics
        if getattr(result, 'model', None):
            row['model'] = result.model
        if reason == 'proposed' and isinstance(answer, str) and 0 < len(answer.encode()) <= _ANSWER:
            row.update(outcome='answered', answer_sha256=sha256(answer.encode()).hexdigest())
            _replace_private_record(fd, f'answer-{ident}.json', _encode({'text': answer}))
            store()
            return answer, row
        sent = reason not in _NOT_SENT and reason not in ('network-not-authorized', 'claude-invalid-request')
        row.update(outcome='unknown' if sent else 'not-sent', reason=reason if reason != 'proposed' else 'empty-or-too-long')
        store()
    raise ConsultError(row['reason'], sent)


def answer_object(text):
    """The JSON object of an answer, also inside one code fence; anything else is refused."""
    raw = text.strip()
    if raw.startswith('```'):
        raw = raw.split('\n', 1)[-1].rsplit('```', 1)[0]
    try:
        value = json.loads(raw, object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        value = None
    if not isinstance(value, dict):
        raise ConsultError('answer-not-json', True)
    return value
