"""Human Resources, technology and quality in the company reports: every row comes from a stored record or receipt."""

import base64
from html import escape
from pathlib import Path
import shutil
import subprocess

from . import consult, hr, platforms, skill_ranking, toolchains
from .words import SPANISH, said, title as _fixed

_STATE = {'proposed': 'proposed', 'training': 'in training', 'trial': 'to be tried out', 'fit': 'fit for the job', 'needs-review': 'needs review',
          'replaced': 'replaced'}
_VERDICT = {'eligible': 'fits', 'irrelevant': 'discarded', 'incompatible': 'incompatible', 'policy-rejected': 'not admitted',
            'review-required': 'not read yet', 'inactive': 'archived'}


_PROOF = {'tool': 'proven in its real tool', 'partly': 'proven in part, the rest was only read', 'reading': 'judged on paper, nothing was run'}
_COMPARED = {'better': 'better with the skill', 'same': 'no difference', 'worse': 'worse with the skill', 'inconclusive': 'inconclusive'}


def _ids(*values):
    """Identifiers are for whoever needs them: closed until asked for, so that the screen shows names and plain words."""
    return ('<details><summary>Identifiers</summary>' + ' '.join(f'<code>{escape(str(v))}</code>' for v in values if v) + '</details>') if any(values) else ''


def _skill(ident):
    """A skill by its name in plain words."""
    return said(escape(ident.replace('-', ' '))) if ident else '—'


def _name(text):
    """The name of a competency: the fixed ones of the catalogue are translated, the ones somebody wrote are kept."""
    if ' '.join(text.split()) in SPANISH:
        return f'<span>{escape(text)}</span>'
    return said(escape(text)) if ' ' in text else _skill(text)  # a competency named after its skill carries an identifier


def _verdict(status, cause=None):
    return {'sample-passed': 'accepted', 'revise': 'not accepted', 'evidence-missing': 'not enough evidence'}.get(status, cause or 'not done')


def _skill_state(capability):
    """How far one skill got, as spans: only `verified` claims that the skill itself was proven."""
    state, proof = capability['state'], _PROOF.get(capability.get('proof'))
    if state == 'given':
        words = ['in the task, not shown to be applied']
    elif state == 'applied-not-run':
        words = ['seen applied in the files', proof]
    elif state == 'skill-ready' and capability.get('cut'):
        words = ['its text did not reach the task']
    else:
        words = [proof if state == 'verified' and proof else state]
    return ' · '.join(f'<span>{escape(word)}</span>' for word in words if word)


def _comparisons(project, people):
    rows, said_so = [], []
    for record in reversed(hr.comparisons(project)):
        person = people.get(record['employee'])
        who = f'<span>{_t(person["title"] if person else record["employee"])}</span>'
        skill, conclusion = record['skill'][0], record['conclusion']
        count = conclusion['samples']
        said_so.append(f'<li>{who} · {_skill(skill)}: <strong>{escape(_COMPARED[conclusion["verdict"]])}</strong> · '
                       f'<span>backed by {count} completed pair{"" if count == 1 else "s"} of {len(record["pairs"])}</span> · '
                       f'<span>{escape(conclusion["why"])}</span>{_ids(record["id"], record["employee"], skill, record["skill"][1])}</li>')
        for pair in record['pairs']:
            for name, label in (('with', 'with the skill'), ('without', 'without the skill')):
                v = pair[name]
                # a text that was not given cannot have been applied, whatever an old record says
                seen = str(sum(a['skill'] == skill for a in v.get('applied', ()))) if v.get('skill_in_task') else 'not given'
                rows.append((_skill(skill), escape(label), escape(_verdict(v.get('status'))),
                             *(f'{v[k]["passed"]}/{v[k]["total"]}' if 'completed' in v else '—' for k in ('criteria', 'steps')),
                             ', '.join(f'<span>{escape(axis)}</span> {score}' for axis, score in v.get('scores', {}).items()) or '—',
                             escape(seen), _e(v.get('tokens')), _e(v.get('seconds'))))
    return ('<p>Each pair is the same practical sample made from nothing: once with the skill and once without its text. '
            'The evaluator was not told which was which. One pair is weak evidence.</p><ul>' + ''.join(said_so) + '</ul>'
            + _table(('Skill', 'Variant', 'Verdict', 'Criteria passed', 'Steps passed', 'Scores', 'Times seen applied', 'Tokens', 'Seconds'), rows))


def _table(head, rows):
    from .company import _table as table
    return table(head, rows) if rows else '<p>Nothing recorded yet.</p>'


def _e(value):
    return escape(str(value)) if value not in (None, '', []) else '—'


def _s(value):
    """Words of somebody, or a dash."""
    return said(_e(value)) if value not in (None, '', []) else '—'


def _t(text):
    """A job title, marked as somebody's words unless it belongs to the permanent staff."""
    return escape(text) if type(_fixed(text)) is str else said(escape(text))


def picture(path, alt, width=520):
    """A small copy inside the report, so it stays one file; without FFmpeg only its place is written."""
    program = shutil.which('ffmpeg') or '/usr/bin/ffmpeg'
    try:
        done = subprocess.run([program, '-loglevel', 'error', '-i', str(path), '-vf', f'scale={width}:-2', '-frames:v', '1', '-f', 'mjpeg', '-q:v', '5', '-'],
                              capture_output=True, timeout=20, stdin=subprocess.DEVNULL)
        if done.returncode == 0 and 0 < len(done.stdout) < 120_000:
            data = base64.b64encode(done.stdout).decode()
            return f'<figure><img alt="{escape(alt, quote=True)}" src="data:image/jpeg;base64,{data}"><figcaption>{escape(alt)}</figcaption></figure>'
    except (OSError, subprocess.SubprocessError):
        pass
    return f'<p>Picture: <code>{escape(Path(path).name)}</code> ({escape(alt)})</p>'


def quality_html(root, result, *, most=4):
    """Verdict of the evaluator, what the tools measured, the pictures and what the correction changed."""
    quality, before = result.get('quality') or {}, result.get('quality_before') or {}
    if not quality and not result.get('opened'):
        return ''
    words = {'sample-passed': 'accepted', 'revise': 'not accepted', 'evidence-missing': 'not enough evidence'}
    out = [f'<p><strong>Independent evaluation:</strong> {escape(words.get(quality.get("status"), "not done"))}'
           + (f' by another employee, who did not make it ({_e(quality.get("model"))}).' if quality else '.')
           + (f' {escape(quality["reason"])}' if quality.get('reason') else '')
           + (f' These exact files: <code>{escape(quality["artifact"][:16])}</code>.' if quality.get('artifact') else '') + '</p>']
    if quality.get('scores'):
        out.append(_table(('What', 'Before the correction', 'Final (0-5, 3 is accepted)', 'Why'), [
            (escape(axis), _e((before.get('scores') or {}).get(axis, {}).get('score')), escape(str(row['score'])), _s(row['why']))
            for axis, row in quality['scores'].items()]))
    if quality.get('criteria'):
        out.append(_table(('Criterion', 'File', 'Verdict', 'Evidence'), [
            (_s(c['text']), f'<code>{escape(c["file"])}</code>', escape(c['verdict']), _s(c['proof'])) for c in quality['criteria']]))
    steps = [(tool, s) for tool, report in (result.get('opened') or {}).items() for s in report['steps']]
    if steps:
        out.append(_table(('Tool', 'Step', 'Result', 'Measured'), [
            (escape(f'{toolchains.get(tool).name} {result["opened"][tool]["version"] or ""}'), escape(s['id']), 'passed' if s['passed'] else 'FAILED',
             escape(s['detail'])) for tool, s in steps]))
    for tool, report in (result.get('opened') or {}).items():
        if report['status'] != 'completed':
            out.append(f'<p>{escape(toolchains.get(tool).name)}: {escape(report["status"])} — {escape(report["reason"])}</p>')
        rows = [(f'<code>{escape(a["file"])}</code>', _e(a.get('size_mm') or a.get('bytes')), f'<code>{escape(a["sha256"][:16])}</code>')
                for a in report.get('artifacts', ())]
        if rows:
            out.append(_table(('Native file', 'Size', 'SHA-256'), rows))
    notes = [note for report in (result.get('opened') or {}).values() for note in report.get('notes') or ()]
    if notes:
        out.append('<h4>What the tool noticed</h4><ul>' + ''.join(f'<li>{escape(note)}</li>' for note in notes[:8]) + '</ul>')
    if result.get('native'):
        out.append(_table(('Program for', 'File', 'Size', 'State'), [
            (escape(r['target']), f'<code>{_e(r.get("file"))}</code>', _e(r.get('bytes')), escape(r['status'] + (
                ', it started inside the isolation' if r.get('started') else ', exported and not started here' if r.get('file') else f': {r["reason"]}')))
            for r in result['native']]))
    if quality.get('applied'):
        out.append('<h4>Skills that can be seen in the work</h4><p>Python checked that both fragments exist, word for word, in the skill and in the file.</p>'
                   + _table(('Skill', 'What it teaches', 'File', 'Where it was applied'), [
                       (f'<code>{escape(a["skill"])}</code>', _s(a['practice']), f'<code>{escape(a["file"])}</code>', f'<code>{escape(a["fragment"])}</code>')
                       for a in quality['applied']]))
    if result.get('problems_before'):
        out.append('<h4>What the first version failed</h4>' + _table(('File', 'Problem'), [
            (f'<code>{escape(name)}</code>', '<br>'.join(escape(text[:300]) if text.startswith('step "') else _s(text[:300]) for text in rows[:4])) for name, rows in result['problems_before'].items()]))
    pictures = [p for report in (result.get('opened') or {}).values() for p in report['pictures']][:most]
    out += [picture(Path(root) / p, f'{Path(p).stem} — real capture') for p in pictures if (Path(root) / p).is_file()]
    return ''.join(out)


def conclusion(project):
    """Who was hired or tried out here, with what proof, and what is missing: the first thing a founder reads."""
    ledger, status = hr._load(project), hr.team(project)
    rows = []
    for person in status['people']:
        if person['id'] in ledger['people']:
            proofs = list(dict.fromkeys(_skill_state(c) for c in person['capabilities'] if c.get('proof')))
            rows.append(f'<li><strong>{_t(person["title"])}</strong>: <span>{escape(_STATE[ledger["people"][person["id"]]["state"]])}</span>'
                        + ''.join(f' · {p}' for p in proofs) + '</li>')
    titles = {p['id']: p['title'] for p in status['people']}
    rows += [f'<li>{_t(titles.get(g["employee"], g["employee"]))} · still missing: <span>{escape(g["missing"])}</span> · <span>{escape(str(g["why"]))}</span></li>' for g in status['gaps']]
    return '<h3>Where things stand</h3>' + ('<ul>' + ''.join(rows) + '</ul>' if rows else '<p>Nobody has been hired or tried out in this project yet.</p>')


def _latest(project):
    """The last evaluation of each competency, newest first."""
    folder, out = project.path('hr', 'searches'), {}
    for path in sorted(folder.glob('*.json'), key=lambda p: p.stat().st_mtime, reverse=True) if folder.is_dir() else ():
        try:
            record = skill_ranking.load(project, path.stem)
        except skill_ranking.RankingError:
            continue
        out.setdefault(record['capability'], record)
    return list(out.values())


def _usage(ws, trials):
    """(employee, purpose, model) -> measured tokens of consultations and samples."""
    rows = {}

    def add(key, metrics, count=1):
        row = rows.setdefault(key, [0, 0, 0, 0.0])
        for n, name in enumerate(('prompt_tokens', 'completion_tokens')):
            row[n] += metrics.get(name) or 0
        row[2] += count
        row[3] += metrics.get('latency_seconds') or 0
    for receipt in consult.listing(ws):
        add((receipt['employee'], receipt['purpose'], receipt['model']), receipt.get('metrics') or {})
    for trial in trials:
        for usage in (trial.get('usage') or {}).values():
            for task in usage['per_task']:
                for model, metrics in task['models'].items():
                    add((trial['employee'], 'sample', model), metrics, metrics['attempts'])
    return [(f'<code>{escape(e)}</code>', escape(p), escape(m), str(a), str(b), str(n), f'{s:.0f}') for (e, p, m), (a, b, n, s) in sorted(rows.items())]


def _shown(trial):
    """The result of one sample as the report tells it: a skill whose text was not in the task is not seen in the work."""
    result = trial.get('result') or {}
    if not result.get('quality'):
        return result
    return {**result, 'quality': {**result['quality'], 'applied': hr._applied(trial)}}


def sections(project):
    """[(id, title, html)] for the company report; empty in a project where Human Resources has nothing yet."""
    ws = project.workspace()
    decisions = platforms.listing(project)
    if not (project.root / 'hr').is_dir():
        return []
    ledger, status = hr._load(project), hr.team(project)
    people = {p['id']: p for p in status['people']}
    cards = [(people[i], card) for i, card in ledger['people'].items() if i in people]
    def who(ident):
        return f'<span>{_t(people[ident]["title"])}</span>' if ident in people else '<span>—</span>'
    out = [('people', 'Human Resources: people', _table(
        ('Employee', 'State', 'Level', 'Hired', 'Competencies and skills', 'Samples'), [
            (f'<strong>{_t(p["title"])}</strong>' + (f'<br><span>replaces</span> {who(c["replaces"])}' if c.get('replaces') else '')
             + (f'<br><span>replaced by</span> {who(c["replaced_by"])}' if c.get('replaced_by') else '')
             + _ids(p['id'], c.get('replaces'), c.get('replaced_by')),
             escape(_STATE[c['state']]), _s(c.get('level')), _e((c.get('hired_at') or '')[:10]),
             '<br>'.join(f'{_name(k["name"])}: {_skill(k["skill"])}'
                         + (f' · {k["stars"]:,}★' if type(k.get('stars')) is int else '')
                         + (' · <span>chosen by the founder</span>' if k.get('chosen') == 'founder' else '')
                         + f' · {_skill_state(k)}' for k in p['capabilities']) + _ids(*(i for k in p['capabilities'] for i in (k['id'], k['skill']))) or '—',
             '<br>'.join(f'<span>sample {n}</span>: <span>{escape(t["status"])}</span>' for n, t in enumerate(p['trials'], 1))
             + _ids(*(t['sample'] for t in p['trials'])) or '—') for p, c in cards])
        + '<h3>What is missing</h3>' + _table(('Employee', 'Missing', 'Why'), [
            (_t(people[g['employee']]['title'] if g['employee'] in people else g['employee']), _name(g['missing']), _e(g['why'])) for g in status['gaps']])
        + ('<h3>Skills waiting for the founder</h3>' + _table(('Skill', 'Source', 'For'), [
            (_skill(s['skill']), _e(s['source']), who(s['employee']) + _ids(s['employee'], s['skill'])) for s in status['skills_waiting_for_the_founder']])
           if status['skills_waiting_for_the_founder'] else ''))]
    history = [(str(r['n']), escape(r['at']), escape(r['kind']), f'<code>{_e(r["employee"])}</code>', _s(r.get('words')),
                _e(r.get('result') or r.get('status') or r.get('skill') or r.get('sample') or r.get('replaces'))) for r in ledger['requests'][-60:]]
    out.append(('hr-history', 'Hiring, training and evaluations', _table(('#', 'Date', 'Action', 'Employee', 'Founder\'s words', 'Result'), history)))
    ranking = ['<p>Stars are those of the whole GitHub repository on the date shown; installs come from skills.sh and are another number. A result covers '
               'the searches listed, not everything that exists.</p>']
    for record in _latest(project):
        winner = record.get('winner')
        reviews = {r['id']: r for r in record['reviews']}
        shown = [r for r in record['ranked'] if r['status'] != 'review-required'][:14]
        ranking.append(f'<h3>{said(escape(record["job"]["needs"]))}</h3><p>{escape(record["at"])} · searches: {escape(", ".join(record["queries"]))} · '
                       f'{record["found"]} candidates · ranking {"complete" if record["complete"] else "INCOMPLETE: some GitHub data is missing"} · '
                       + (f'chosen <strong>{escape(winner["id"])}</strong> with {winner["stars"]:,}★' if winner else f'no winner ({escape(record["status"])})') + '</p>'
                       + _table(('Candidate', 'Stars', 'Installs', 'Commit', 'Licence', 'Verdict', 'Reason'), [
                           (f'<code>{escape(r["id"])}</code>', f'{r["stars"]:,}', _e(r['installs']), f'<code>{_e((r["commit"] or "")[:10])}</code>',
                            _e((reviews.get(r['id']) or {}).get('licence') or r['license']),
                            escape('needs the founder' if (reviews.get(r['id']) or {}).get('founder') else 'CHOSEN' if winner and winner['id'] == r['id']
                                   else _VERDICT[r['status']]), _e(r['evidence'])) for r in shown]))
    if len(ranking) > 1:
        out.append(('skill-ranking', 'Skills compared by GitHub stars', ''.join(ranking)))
    tools = toolchains.survey()
    machine = tools['machine']
    chosen = ''.join(
        f'<h3>{said(escape(d["product"]))}</h3><p>For {escape(d["destination"])}. Decision: <strong>{_e(next((o["name"] for o in d["ranked"] if o["id"] == d["chosen"]), "none is viable"))}'
        f'</strong> · {escape(d["at"])} · weights {escape(", ".join(f"{k} {v}" for k, v in d["weights"].items()))}</p>'
        + _table(('Option', 'Score', 'Blockers', 'Cost', 'Evidence', 'Risks'), [
            (_s(o['name']), f'{o["score"]:.2f}', _s('; '.join(o['blockers'])), _s(o['cost']), _s(o['proof']), _s('; '.join(o['risks']))) for o in d['ranked']])
        for d in decisions)
    out.append(('technology', 'Technology and tools', chosen + '<h3>Tools of this machine</h3><p>' + escape(
        f'{machine["linux"]}, {machine["cpus"]} CPU, {machine["memory_gb"]} GB, GPU {machine["gpu"]}, free disk {machine["free_gb"]}') + '</p>' + _table(
        ('Tool', 'State', 'Versions', 'Checks here', 'Licence', 'Detail'), [
            (escape(t['name']), escape(t['state']), _e(', '.join(f'{r["scope"]} {r["version"]}' for r in t['found'] if r['version'])),
             _e(', '.join(t['checks'])), escape(t['licence']), _e('; '.join(r['detail'] for r in t['found'] if r['detail']) or t['terms'])) for t in tools['tools']])))
    if hr.comparisons(project):
        out.append(('comparisons', 'With and without the skill', _comparisons(project, people)))
    trials = [hr._trial(project, t) for card in ledger['people'].values() for t in card['trials']]
    compared = [hr._trial(project, v['trial']) for r in hr.comparisons(project) for pair in r['pairs'] for v in pair.values()]
    if trials:
        out.append(('samples', 'Practical tests', ''.join(
            f'<h3>{said(escape(t["org"]["product"]))}</h3><p>{who(t["employee"])} · {escape(t["at"][:10])} · <strong>{escape(t["status"])}</strong>'
            + (f' · <span>cause</span>: <span>{escape(t["cause"])}</span>' if t.get('cause') else '')
            + (f' · <span>waiting</span>: <span>{escape(t["waiting"])}</span>' if t.get('waiting') else '') + '</p>'
            + _ids(t['employee'], t['id'], f'hr/trials/{t["id"]}/product') + _table(('File', 'Level', 'Problems'), [
                (f'<code>{escape(d["path"])}</code>', _e(d['level'] or d['state']), _e('; '.join(d['problems']))) for d in (t.get('result') or {}).get('deliverables', ())])
            + quality_html(project.root, _shown(t)) for t in reversed(trials[-6:]))))
    used = _usage(ws, [*trials, *compared])
    if used:  # somebody hired a moment ago has used nothing yet, and an empty section fails the report
        out.append(('hr-usage', 'Model usage of Human Resources', '<p>Measured by the client that ran each generation; not an invoice.</p>' + _table(
            ('Employee', 'For', 'Model', 'Input tokens', 'Output tokens', 'Generations', 'Seconds'), used)))
    return out
