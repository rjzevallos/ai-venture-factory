"""Local aggregate-only Factory model usage audit; never calls a provider."""

from collections import defaultdict
from hashlib import sha256
import json
from math import isfinite
import os
import re
import stat

from . import profiles

_DIRECTOR_FIELDS = ('input_tokens','output_tokens','cache_creation_input_tokens','cache_read_input_tokens')
_WORKER_FIELDS = ('prompt_tokens','completion_tokens','reasoning_tokens','cached_tokens')


def _sum(samples, key):
    values = [sample[key] for sample in samples if type(sample.get(key)) is int and sample[key] >= 0]
    return sum(values) if values else None


def _mean(samples, key):
    values = [sample[key] for sample in samples if type(sample.get(key)) in (int,float)
              and 0 <= sample[key] <= 10**9 and isfinite(sample[key])]
    return round(sum(values) / len(values), 6) if values else None


def attempt_model(record):
    """Model of one attempt as its receipt says; a receipt that only names the profile means that profile's worker."""
    if record.get('model') or not record.get('profile'):
        return record.get('model')
    try:
        return profiles._catalogue()['profiles'][record['profile']]['worker']['model']
    except (profiles.ProfileError, KeyError, TypeError):
        return None


def receipt_rows(view):
    """One row per task and model, from every attempt that model made, whatever profile is active now. An attempt
    of a paused task counts only when it has metrics: without them the request was refused before generating."""
    paused = defaultdict(list)
    for pause in view.get('pauses') or ():
        paused[pause['task_id']] += [a for a in pause.get('attempts', ()) if a.get('metrics')]
    rows = []
    for row in view['tasks']:
        own = row.get('attempts') or ([row] if row.get('metrics') else [])
        made = [*paused.get(row.get('task_id'), ()), *own]
        if not made:
            if row.get('state') not in ('pending', 'paused'):
                rows.append(row)
            continue
        groups = defaultdict(list)
        for attempt in made:
            groups[attempt_model(attempt) or attempt_model(row)].append(attempt)
        final = (attempt_model(own[-1]) or attempt_model(row)) if own else None
        for model, attempts in groups.items():
            rows.append({'task_id': row.get('task_id'), 'harness': row['harness'], 'model': model, 'attempts': attempts,
                         'state': row['state'] if own and model == final else 'superseded',
                         'repair_attempts': sum(a.get('kind') == 'repair' for a in attempts)})
    return rows


def summarize_attempts(rows, *, source):
    groups = defaultdict(list)
    for row in rows:
        if row.get('state') != 'pending':
            model = row.get('model') or next((a['model'] for a in row.get('attempts', ()) if a.get('model')),None)
            groups[model, row['harness']].append(row)
    result = []
    for (model,harness), members in groups.items():
        attempts = [attempt for row in members for attempt in row.get('attempts', [row])]
        samples = [attempt['metrics'] for attempt in attempts if attempt.get('metrics')]
        result.append({'model':model, 'harness':harness, 'evidence':source,
                       'attempt_records':len(attempts), 'observed_inferences':len(samples) if source=='measured' else 0,
                       'simulated_inferences':len(samples) if source=='simulated' else 0,
                       **{key:_sum(samples,key) for key in _WORKER_FIELDS},
                       'mean_latency_seconds':_mean(samples,'latency_seconds'),
                       'mean_generation_tokens_per_second':_mean(samples,'generation_tokens_per_second'),
                       'passed_proposals':sum(x['state']=='proposed' for x in members),
                       'blocked_attempts':sum(x.get('outcome',x.get('state')) in ('claimed','blocked') for x in attempts),
                       'rejected_attempts':(sum(x.get('outcome')=='rejected' for x in attempts)
                                            if all('attempts' in row for row in members) else None),
                       'repair_attempts':_sum(members,'repair_attempts'),
                       'escalation_records':sum(x['state']=='blocked' for x in members),
                       'reported_cost_eur':None})
    return sorted(result, key=lambda x:(x['harness'],x['model'] or ''))


def director_usage(paths):
    """Deduplicate cumulative usage by message ID within a session; read no prompt fields."""
    result = []
    for path in paths:
        calls = {}
        try:
            with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as handle:
                info = os.fstat(handle.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 128_000_000:
                    continue
                for line in handle:
                    if len(line) > 2_000_000:
                        continue
                    try:
                        entry = json.loads(line)
                    except (ValueError, RecursionError):
                        continue
                    if not isinstance(entry, dict) or entry.get('type') != 'assistant' or not isinstance(entry.get('message'), dict):
                        continue
                    message = entry['message']; model = message.get('model'); ident = message.get('id'); u = message.get('usage')
                    if (not isinstance(u, dict) or not isinstance(ident, str) or not isinstance(model, str)
                            or not re.fullmatch(r'[A-Za-z0-9._/-]{1,90}', model)):
                        continue
                    row = calls.setdefault((model,ident), {})
                    for key in _DIRECTOR_FIELDS:
                        v = u.get(key)
                        if type(v) is int and 0 <= v <= 10**12:
                            row[key] = max(v,row.get(key,0))
        except OSError:
            continue
        groups = defaultdict(list)
        for (model,_), values in calls.items():
            if values:
                groups[model].append(values)
        result.extend({'session':sha256(path.name.encode()).hexdigest()[:12], 'model':model,
                       'usage_records':len(samples), **{key:_sum(samples,key) for key in _DIRECTOR_FIELDS}}
                      for model,samples in sorted(groups.items()))
    return result


