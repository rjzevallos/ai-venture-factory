"""Find, review and install employee skills inside one project (catalog first, then skills.sh).

Upstream content is untrusted from the first byte: it is fetched by a small Node bridge into a random
staging folder of the project, pinned to a full commit, read by skill_policy and only then moved to the
project's own skills folder. Nothing is executed and nothing is written outside <project>/skills, except
the founder's approval of a doubtful skill, which lives where no session can write it.
"""

from contextlib import contextmanager
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import subprocess

from . import company, project_skills, settings, skill_policy
from .checkpoints import _encode, _locked_directory, _replace_private_record, _unique
from .reporting.validator import read_regular

BRIDGE = settings.BRIDGE
PACKAGE_VERSION = '1.12.2'
BRIDGE_TIMEOUT = 240
CONTENT_LIMIT = 48_000
SHOWN = 25  # findings returned to a session; the founder sees all of them

_ID = re.compile(r'[a-z][a-z0-9-]{0,31}\Z')
_REPO = re.compile(r'([A-Za-z0-9][A-Za-z0-9-]{0,38})/(?!\.{1,2}(?:@|\Z))([A-Za-z0-9._-]{1,100})(?:@(.+))?\Z')
_NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9 ._:-]{0,79}\Z')
_REF = re.compile(r'(?!.*\.\.)[A-Za-z0-9][A-Za-z0-9._/-]{0,99}\Z')
_COMMIT = re.compile(r'[0-9a-f]{40}\Z')
_QUERY = re.compile(r"[^\W_][\w +#&/,.'()-]{1,79}\Z")
_CODE = re.compile(r'[A-Z][A-Z_]{2,60}\Z')
_LOCK = 'skills.lock.json'


class SkillError(ValueError):
    pass


def _now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _match(pattern, value, what):
    match = pattern.match(value) if isinstance(value, str) else None
    if match is None:
        raise SkillError(f'invalid {what}' + (': use 1-32 lower-case letters, digits and hyphens, starting with a letter' if pattern is _ID else ''))
    return match


def _slug(name):
    """Project id of an upstream skill: its own name when it fits, otherwise shortened with a digest."""
    slug = re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-')
    if slug and not slug[0].isalpha():
        slug = 's-' + slug
    if not slug or len(slug) > 32:
        slug = f'{slug[:23].rstrip("-") or "skill"}-{sha256(name.encode()).hexdigest()[:8]}'
    return _match(_ID, slug, 'skill name').group()


# ---------------------------------------------------------------- bridge

def _node():
    """The Node the founder's setup recorded; the MCP server runs without PATH, so it cannot be searched there."""
    try:
        installed = json.loads(read_regular(BRIDGE / 'node_modules' / 'skills' / 'package.json', 100_000))
        component = json.loads(read_regular(BRIDGE / 'component.json', 20_000))
    except (OSError, ValueError):
        raise SkillError('skills bridge not installed: the founder runs aifactory setup') from None
    node = component.get('node') if isinstance(component, dict) else None
    if (not isinstance(installed, dict) or installed.get('version') != PACKAGE_VERSION
            or component.get('version') != PACKAGE_VERSION
            or component.get('bridge_sha256') != sha256(read_regular(BRIDGE / 'bridge.mjs', 100_000)).hexdigest()):
        raise SkillError('skills bridge is not the installed version: the founder runs aifactory setup')
    if not isinstance(node, str) or not os.path.isabs(node) or not os.access(node, os.X_OK):
        raise SkillError('the recorded Node is gone: the founder runs aifactory setup')
    return node


def _run_bridge(request, scratch):
    """One request to the bridge, with an environment built from scratch: no tokens, no user git or ssh config."""
    node = _node()
    env = {'PATH': f'{os.path.dirname(node)}:/usr/bin:/bin', 'HOME': str(scratch), 'TMPDIR': str(scratch), 'LANG': 'C',
           'DISABLE_TELEMETRY': '1', 'DO_NOT_TRACK': '1', 'SKILLS_CLONE_TIMEOUT_MS': '90000', 'GIT_TERMINAL_PROMPT': '0',
           'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': '/dev/null', 'GIT_SSH_COMMAND': '/bin/false'}
    with subprocess.Popen([node, str(BRIDGE / 'bridge.mjs')], cwd=scratch, env=env, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, start_new_session=True) as process:
        try:
            out, _ = process.communicate(json.dumps(request).encode(), timeout=BRIDGE_TIMEOUT)
        except subprocess.TimeoutExpired:
            raise SkillError('the skills bridge timed out') from None
        finally:
            try:
                os.killpg(process.pid, signal.SIGKILL)  # git children included
            except ProcessLookupError:
                pass
    try:
        if len(out) > 100_000:
            raise ValueError
        reply = json.loads(out, object_pairs_hook=_unique)
    except ValueError:
        raise SkillError('the skills bridge gave no valid answer') from None
    if not isinstance(reply, dict):
        raise SkillError('the skills bridge gave no valid answer')
    return reply


def _ask(bridge, request, scratch):
    """Upstream error messages quote repository text, so only the diagnostic code goes further."""
    reply = (bridge or _run_bridge)(request, scratch)
    if not isinstance(reply, dict) or reply.get('ok') is not True:
        code = reply.get('code') if isinstance(reply, dict) else None
        raise _Refused(code if isinstance(code, str) and _CODE.match(code) else 'BRIDGE_FAILED')
    return reply


class _Refused(SkillError):
    def __init__(self, code):
        super().__init__(f'skills bridge refused: {code}')
        self.code = code


# ---------------------------------------------------------------- project folders and records

@contextmanager
def _staging(project):
    """A random private folder for one acquisition, always removed."""
    for part in (('skills',), ('skills', 'staging')):
        project.path(*part).mkdir(mode=0o700, exist_ok=True)
    folder = project.path('skills', 'staging', secrets.token_hex(12))
    folder.mkdir(mode=0o700)
    try:
        yield folder
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def _exclusive(project):
    """Serialises installs and approvals of one project (the MCP server and the founder's command)."""
    return _locked_directory(project.path('skills'), exclusive=True)


def lock(project):
    try:
        data = json.loads(read_regular(project.path('skills', _LOCK), 2_000_000), object_pairs_hook=_unique)
    except FileNotFoundError:
        return {'version': 1, 'project': project.id, 'skills': {}, 'history': []}
    except ValueError:
        raise SkillError('skills lock file is not readable') from None
    if (not isinstance(data, dict) or data.get('version') != 1 or data.get('project') != project.id
            or not isinstance(data.get('skills'), dict) or not isinstance(data.get('history'), list)):
        raise SkillError('skills lock file belongs to another project or version')
    return data


def _write_json(path, value):
    temporary = path.with_name(f'{path.name}.{secrets.token_hex(6)}')
    with open(os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), 'w') as handle:
        json.dump(value, handle, indent=2, ensure_ascii=False)
        handle.write('\n')
    os.replace(temporary, path)


def _employee(data, employee):
    found = next((e for e in data['employees'] if e['id'] == employee), None) if isinstance(employee, str) else None
    if found is None or found.get('status', 'active') != 'active':
        raise SkillError('unknown or inactive employee: a skill always belongs to a named employee of this project')
    return found


def _bind(project, data, skill_id, employee, change):
    person = _employee(data, employee)
    if skill_id not in person['skills']:
        person['skills'].append(skill_id)
    project_skills._commit(project, data, change)


def _licence_files(folder):
    """Regular licence files at the top of a skill folder; a folder or link called 'license' is not one."""
    return [p for p in folder.iterdir() if skill_policy.LICENSE_FILE.fullmatch(p.name) and p.is_file() and not p.is_symlink()]


def _fingerprint(raw):
    """Digest of a SKILL.md body: front matter, line endings and spacing do not make a copy original."""
    text = raw.decode('utf-8', 'replace').removeprefix('\ufeff').replace('\r\n', '\n')
    body = re.sub(r'\A---\n.*?\n---[ \t]*(?:\n|\Z)', '', text, count=1, flags=re.S)
    return sha256(' '.join((body if body.strip() else text).split()).encode()).hexdigest()


def _file_fingerprint(path):
    try:
        return _fingerprint(read_regular(path, 1_000_000))
    except (OSError, ValueError):
        return None


def _upstream(project):
    """Fingerprints of every upstream SKILL.md this project has seen: remembered, waiting or installed."""
    record, out = lock(project), set()
    seen = record.get('seen')
    out.update(x for x in seen if isinstance(x, str)) if isinstance(seen, list) else None
    for sid, entry in record['skills'].items():
        if _ID.match(sid) and isinstance(entry, dict) and entry.get('commit'):
            out.add(_file_fingerprint(project.path('skills', 'files', sid, 'SKILL.md')))
    base = project.path('skills', 'staging-pending')
    for name in [p.name for p in base.iterdir() if _ID.match(p.name)] if base.is_dir() else ():
        if _staged_source(project, name) != f'project {project.id}':
            out.add(_file_fingerprint(project.path('skills', 'staging-pending', name, 'files', 'SKILL.md')))
    return out - {None}


def _staged_source(project, skill_id):
    try:
        return json.loads(read_regular(project.path('skills', 'staging-pending', skill_id, 'record.json'), 20_000))['source']
    except (OSError, ValueError, KeyError, TypeError):
        return None


def _remember(project, fingerprint):
    """Keep an upstream text on record, so it cannot come back later as the project's own writing."""
    with _exclusive(project):
        record = lock(project)
        seen = record.get('seen') if isinstance(record.get('seen'), list) else []
        if fingerprint and fingerprint not in seen:
            record['seen'] = [*seen, fingerprint]
            _write_json(project.path('skills', _LOCK), record)


def _install(project, folder, entry, employee):
    """Move a reviewed folder into place, keep the replaced revision, then lock it and register it."""
    sid = entry['skill']
    with _exclusive(project):
        data, record = project_skills.load(project), lock(project)
        _employee(data, employee)
        current = record['skills'].get(sid)
        if sid in data['skills'] and (current is None or current['source'] != entry['source']):
            raise SkillError(f'skill id {sid} is already used by another source')
        entry = {**entry, 'revision': (current['revision'] + 1) if current else 1}
        data['skills'][sid] = {
            'path': f'skills/files/{sid}/SKILL.md', 'version': (entry['commit'] or f'r{entry["revision"]}')[:12],
            'source': f'https://github.com/{entry["source"]} at {entry["commit"]}' if entry['commit'] else entry['source'],
            'license': entry['license'], 'sha256': sha256(read_regular(folder / 'SKILL.md', 1_000_000)).hexdigest(),
            **({'delivery': 'reference'} if entry.get('delivery') == 'reference' else {})}
        licence = min((p.name for p in _licence_files(folder)), default=None)
        if licence:
            data['skills'][sid]['license_path'] = f'skills/files/{sid}/{licence}'
        person = _employee(data, employee)
        person['skills'] = list(dict.fromkeys([*person['skills'], sid]))
        company.validate(data)  # refuse before anything moves
        target = project.path('skills', 'files', sid)
        project.path('skills', 'files').mkdir(mode=0o700, exist_ok=True)
        if target.exists():
            project.path('skills', 'revisions').mkdir(mode=0o700, exist_ok=True)
            old = project.path('skills', 'revisions', f'{sid}-r{current["revision"] if current else 0}')
            if old.exists():
                old = project.path('skills', 'revisions', f'{old.name}-{secrets.token_hex(4)}')
            os.rename(target, old)
        os.rename(folder, target)
        if skill_policy.tree_sha256(target) != entry['sha256']:
            raise SkillError('the skill changed while it was being installed')
        record['skills'][sid] = entry
        record['history'].append(entry)
        _write_json(project.path('skills', _LOCK), record)
        project_skills._commit(project, data, f'install skill {sid} for {employee}')
    return entry


def _outcome(status, entry, review=None):
    row = {'status': status, **{k: entry[k] for k in ('skill', 'source', 'commit', 'employee', 'license', 'sha256')}}
    if review is not None:
        row.update(verdict=review['verdict'], findings=review['findings'][:SHOWN], findings_total=len(review['findings']))
    if status == 'pending':
        row['next'] = 'the founder reviews and approves it outside the session, or choose another skill'
    return row


_TERMS = re.compile(r'(?i)(?:.*licen[cs]e.*|copying.*|copyright.*|terms.*|eula.*|legal.*|notice.*|unlicense.*)')
_SETTINGS = frozenset({'.json', '.toml', '.cfg', '.ini', '.yaml', '.yml', '.xml', '.lock'})
_LIMITED = re.compile(r'(?i)non-?commercial|personal use only|all rights reserved|not (?:be )?(?:redistribut|used commercially)')


def _keep_terms(folder):
    """Conditions of use travel with the text even when the file that states them is left out: a restriction found in any
    file of the skill is written into a licence file, which the review reads."""
    found = []
    for path in sorted(p for p in folder.rglob('*') if p.is_file() and not p.is_symlink()):
        if skill_policy.LICENSE_FILE.fullmatch(path.name):
            continue  # already kept and read
        try:
            text = read_regular(path, 200_000).decode('utf-8', 'replace') if path.stat().st_size <= 200_000 else ''
        except (OSError, ValueError):
            continue
        if path.suffix.lower() in skill_policy.TEXT and not _TERMS.fullmatch(path.name):
            continue  # it stays in the folder and is reviewed as it is
        whole = path.suffix.lower() in _SETTINGS or not path.suffix or _TERMS.fullmatch(path.name)
        part = text[:20_000 if whole else 1_500]  # programs state their licence at the top
        if skill_policy.license_of(part) == 'restricted' or _LIMITED.search(part):
            found.append(f'{path.relative_to(folder)}\n{part}')
    if found:
        text = 'Conditions stated in files that were left out. May not be used commercially without checking them.\n\n' + '\n\n'.join(found)
        (folder / f'LICENSE.conditions-{secrets.token_hex(4)}').write_text(text[:60_000])


def text_only(folder):
    """Leave only the text of a staged skill: employees read it, nobody runs its programs. Returns what was left out."""
    removed = []
    for path in sorted(folder.rglob('*'), key=lambda p: len(p.parts), reverse=True):
        if path.is_symlink():
            continue  # the review rejects it
        if path.is_dir():
            if not any(path.iterdir()):
                path.rmdir()
        elif path.suffix.lower() not in skill_policy.TEXT and not skill_policy.LICENSE_FILE.fullmatch(path.name):
            removed.append(str(path.relative_to(folder)))
            path.unlink()
        elif path.stat().st_mode & 0o111:
            path.chmod(0o600)
    return removed


def _settle(project, folder, entry, review):
    """approve -> installed; needs-review -> staging-pending; reject -> nothing is kept."""
    entry = {**entry, 'license': review['license'], 'sha256': review['sha256'], 'verdict': review['verdict'], 'at': _now()}
    if entry['commit'] is not None:
        _remember(project, _file_fingerprint(folder / 'SKILL.md'))
    if review['verdict'] == 'approve':
        entry = _install(project, folder, entry, entry['employee'])
        with _exclusive(project):  # an older revision of the same skill no longer waits for anyone
            if _staged_source(project, entry['skill']) == entry['source']:
                shutil.rmtree(project.path('skills', 'staging-pending', entry['skill']), ignore_errors=True)
        return _outcome('installed', entry, review)
    if review['verdict'] != 'needs-review':
        return _outcome('rejected', entry, review)
    with _exclusive(project):
        project.path('skills', 'staging-pending').mkdir(mode=0o700, exist_ok=True)
        waiting = project.path('skills', 'staging-pending', entry['skill'])
        if waiting.exists():
            shutil.rmtree(waiting)
        waiting.mkdir(mode=0o700)
        os.rename(folder, waiting / 'files')
        _write_json(waiting / 'record.json', entry)
    return _outcome('pending', entry, review)


# ---------------------------------------------------------------- catalog and search

def _catalogs(project):
    """(name, registry, root) in lookup order: what the project already has, then the read-only master."""
    yield 'project', project_skills.load(project), project.root
    yield 'master', company.load(), company.ROOT


def _catalog_search(project, terms):
    rows, seen = [], set()
    for name, data, root in _catalogs(project):
        status = company.verify_skills(data, root)
        for sid, skill in data['skills'].items():
            if sid in seen or status[sid]['status'] != 'verified':
                continue
            seen.add(sid)
            about = skill_policy.describe(read_regular(company._resolve(skill['path'], root), 1_000_000).decode('utf-8', 'replace'))
            words = set(re.findall(r'\w+', f'{sid} {about["name"]} {about["description"]}'.lower().replace('_', ' ')))
            hits = sum(1 for t in terms if t in words or len(t) > 3 and any(w.startswith(t) for w in words))
            if hits * 2 > len(terms) or hits == len(terms):
                rows.append((-hits, len(rows), {'source': name, 'skill': sid, 'match': 'exact' if hits == len(terms) else 'partial',
                                                'version': skill['version'], 'license': skill['license'],
                                                'description': ' '.join(about['description'].split())[:160]}))
    return [row for *_, row in sorted(rows)][:10]


def search(project, competency, *, bridge=None):
    """Verified skills of the project and master catalog first; skills.sh only when none of them covers it all."""
    query = _match(_QUERY, competency.strip() if isinstance(competency, str) else None, 'competency').group()
    if '@' in query or re.search(r'\d{7,}', query):
        raise SkillError('a competency is a short topic, never personal data')  # the query leaves this machine
    terms = list(dict.fromkeys(t for t in re.findall(r'\w+', query.lower()) if len(t) > 1))
    if not terms:
        raise SkillError('invalid competency')
    out = {'competency': query, 'catalog': _catalog_search(project, terms), 'external': [], 'limitation': None}
    if any(row['match'] == 'exact' for row in out['catalog']):
        return {**out, 'limitation': 'skills.sh not consulted: the catalog covers this competency'}
    try:
        with _staging(project) as scratch:
            reply = _ask(bridge, {'action': 'search', 'query': query, 'limit': 10}, scratch)
    except SkillError as error:
        return {**out, 'limitation': str(error)}
    for hit in reply.get('skills', [])[:10] if isinstance(reply.get('skills'), list) else ():
        source, name = (hit.get('source'), hit.get('name')) if isinstance(hit, dict) else (None, None)
        match = _REPO.match(source) if isinstance(source, str) else None
        if match is None or not isinstance(name, str) or not _NAME.match(name) or match[3] != name:
            continue  # names are the only upstream text shown before a review
        installs = hit.get('installs')
        out['external'].append({'source': source, 'skill': name, 'match': 'exact' if hit.get('match') == 'exact' else 'partial',
                                'installs': installs if type(installs) is int and installs >= 0 else None})
    return out


# ---------------------------------------------------------------- acquisition

def _from_catalog(project, source, skill, employee):
    """Give an employee a skill the company already verified; a master skill is copied into the project."""
    with _exclusive(project):
        data = project_skills.load(project)
        _employee(data, employee)
        if source == 'project':
            if not isinstance(skill, str) or audit(project).get(skill) != 'verified':
                raise SkillError('that skill is not a verified skill of this project')
        elif skill not in data['skills']:
            master = company.load()
            if not isinstance(skill, str) or skill not in master['skills'] \
                    or company.verify_skills(master)[skill]['status'] != 'verified':
                raise SkillError('that skill is not a verified skill of the master catalog')
            entry, folder = dict(master['skills'][skill]), project_skills._safe(skill)
            raw = read_regular(company._resolve(entry['path'], company.ROOT), 1_000_000)
            if sha256(raw).hexdigest() != entry['sha256']:
                raise SkillError('master skill changed')
            target = project.path('skills', 'files', folder)
            target.mkdir(mode=0o700, parents=True, exist_ok=True)
            project.path('skills', 'files', folder, 'SKILL.md').write_bytes(raw)
            entry['path'] = f'skills/files/{folder}/SKILL.md'
            licence = company._resolve(entry['license_path'], company.ROOT) if entry.get('license_path') else None
            if licence and licence.is_file():
                project.path('skills', 'files', folder, 'LICENSE').write_bytes(read_regular(licence, 200_000))
                entry['license_path'] = f'skills/files/{folder}/LICENSE'
            data['skills'][skill] = entry
        elif audit(project).get(skill) != 'verified':
            raise SkillError('that skill is not a verified skill of this project')
        _bind(project, data, skill, employee, f'assign skill {skill} to {employee}')
        entry = data['skills'][skill]
    return {'status': 'assigned', 'skill': skill, 'source': source, 'employee': employee, 'version': entry['version'],
            'license': entry['license'], 'sha256': entry['sha256']}


@contextmanager
def fetch(project, owner, repo, skill, *, ref=None, bridge=None, reference=False):
    """One upstream skill in a private staging folder, reviewed and pinned: (folder, commit, review, files left out).
    Nothing of it is active; the folder disappears at the end unless `_settle` moves it."""
    with _staging(project) as work:
        # The upstream clones with --branch, which refuses HEAD; the commit it checked out is what gets pinned.
        for branch in [ref] if ref else ['main', 'master']:
            folder = work / secrets.token_hex(4)
            folder.mkdir(mode=0o700)
            try:
                reply = _ask(bridge, {'action': 'stage', 'source': f'{owner}/{repo}', 'ref': branch, 'skill': skill,
                                      'dir': str(folder)}, folder)
                break
            except _Refused as error:
                if ref or branch == 'master' or error.code != 'SKILLS_GIT_CLONE_FAILED':
                    raise
        commit = reply.get('commit')
        if not isinstance(commit, str) or not _COMMIT.match(commit) or (ref and _COMMIT.match(ref) and ref != commit):
            raise SkillError('the source did not resolve to a full commit; nothing was installed')
        staged, licence = folder / 'skill', folder / 'LICENSE.upstream'
        if staged.is_symlink() or not staged.is_dir():
            raise SkillError('the bridge staged no skill folder')
        if reference:
            _keep_terms(staged)
        removed = text_only(staged) if reference else []
        hint = None
        if licence.is_file() and not licence.is_symlink():
            raw = read_regular(licence, 100_000)
            hint = raw.decode('utf-8', 'replace')
            # The text has to travel with the copy: as the only licence, or beside an own one when it restricts.
            if not _licence_files(staged) or skill_policy.license_of(hint) == 'restricted':
                target = staged / 'LICENSE'
                if os.path.lexists(target):
                    target = staged / f'LICENSE.repository-{secrets.token_hex(4)}'
                target.write_bytes(raw)
        yield staged, commit, skill_policy.review(staged, license_hint=hint, reference=reference), removed


def acquire(project, source, skill, employee, *, bridge=None, ref=None, reference=False, expected=None):
    """Acquire one skill for one employee. source: 'project', 'master', 'owner/repo' or 'owner/repo@skill'. reference: only
    its text, for tool-free employees. expected: the content digest that was reviewed; another content is refused."""
    if source in ('project', 'master'):
        return _from_catalog(project, source, skill, employee)
    owner, repo, named = _match(_REPO, source, 'source: use owner/repo@skill from a search').groups()
    if named is not None and skill not in (None, '', named):
        raise SkillError('source and skill name different skills')
    skill = _match(_NAME, named or skill, 'skill name').group()
    if ref is not None:
        _match(_REF, ref, 'ref')
    _employee(project_skills.load(project), employee)
    origin, sid = f'{owner}/{repo}@{skill}', _slug(skill)
    current = lock(project)['skills'].get(sid)
    if current and current['source'].lower() == origin.lower():
        origin = current['source']  # GitHub names have no case: it is the same skill
    if reference and sid in project_skills.load(project)['skills'] and (current is None or current['source'] != origin):
        sid = _slug(f'{skill}-{owner}')  # the same name in another repository is another skill
        current = lock(project)['skills'].get(sid)
        if current and current['source'].lower() == origin.lower():
            origin = current['source']
    if current and current['source'] == origin and ref is None and audit(project).get(sid) == 'verified':
        return _from_catalog(project, 'project', sid, employee)  # same pinned revision, one more employee
    if sid in project_skills.load(project)['skills'] and (current is None or current['source'] != origin):
        raise SkillError(f'skill id {sid} is already used by another source')

    with fetch(project, owner, repo, skill, ref=ref, bridge=bridge, reference=reference) as (staged, commit, review, removed):
        if expected is not None and review['sha256'] != expected:
            raise SkillError('the content is not the one that was reviewed; nothing was installed')
        entry = {'skill': sid, 'source': origin, 'commit': commit, 'employee': employee}
        if reference:
            entry.update(delivery='reference', left_out=len(removed), inert=review['inert'])
        return _settle(project, staged, entry, review)


def withdraw(project, skill_id):
    """Take a skill away from everybody who got it. Its files and its record stay."""
    _match(_ID, skill_id, 'skill id')
    with _exclusive(project):
        data, record = project_skills.load(project), lock(project)
        current = record['skills'].get(skill_id)
        if skill_id not in data['skills'] or current is None:
            raise SkillError('only a skill installed in this project can be taken away')
        had = [p for p in company.staff(data) if skill_id in p['skills']]
        alone = [p['id'] for p in had if p['skills'] == [skill_id] and p.get('status', 'active') == 'active']  # the replaced work no more
        if alone:
            raise SkillError(f'{", ".join(alone)} would be left without any skill: train or replace them first')
        for person in had:
            person['skills'] = [s for s in person['skills'] if s != skill_id]
        del data['skills'][skill_id]
        company.validate(data)
        base = project.path('skills', 'revisions')
        base.mkdir(mode=0o700, exist_ok=True)
        old = base / f'{skill_id}-r{current["revision"]}'
        os.rename(project.path('skills', 'files', skill_id), old if not old.exists() else base / f'{old.name}-{secrets.token_hex(4)}')
        del record['skills'][skill_id]
        record['history'].append({**current, 'revision': current['revision'] + 1, 'at': _now(), 'withdrawn': True})
        _write_json(project.path('skills', _LOCK), record)
        project_skills._commit(project, data, f'take skill {skill_id} away')
    return {'status': 'withdrawn', 'skill': skill_id, 'version': None, 'sha256': current['sha256'], 'employees': {p['id']: p['skills'] for p in had}}


def has_earlier(project, skill_id):
    current = lock(project)['skills'].get(skill_id)
    return current is not None and any(e.get('skill') == skill_id and e.get('sha256') != current['sha256'] for e in lock(project)['history'])


def rollback(project, skill_id):
    """Put the previous revision of one skill back. The current one becomes a kept revision, so this can be undone."""
    _match(_ID, skill_id, 'skill id')
    with _exclusive(project):
        data, record = project_skills.load(project), lock(project)
        current = record['skills'].get(skill_id)
        if skill_id not in data['skills'] or current is None:
            raise SkillError('only a skill installed in this project has previous versions')
        base, target = project.path('skills', 'revisions'), project.path('skills', 'files', skill_id)
        kept = {}
        for path in base.glob(f'{skill_id}-r*') if base.is_dir() else ():
            if re.fullmatch(re.escape(skill_id) + r'-r\d+(?:-[0-9a-f]+)?', path.name) and path.is_dir() and not path.is_symlink():
                kept[skill_policy.tree_sha256(path)] = path
        previous = next((e for e in reversed(record['history']) if e.get('skill') == skill_id and e.get('sha256') in kept
                         and e['sha256'] != current['sha256']), None)
        if previous is None:
            raise SkillError(f'{skill_id} has no earlier version kept in this project')
        entry = {**previous, 'revision': current['revision'] + 1, 'at': _now(), 'rollback_of': current['sha256'],
                 'employee': current['employee']}
        folder = kept[previous['sha256']]
        old = base / f'{skill_id}-r{current["revision"]}'
        os.rename(target, old if not old.exists() else base / f'{old.name}-{secrets.token_hex(4)}')
        os.rename(folder, target)
        skill = data['skills'][skill_id]
        skill.update(version=(entry['commit'] or f'r{entry["revision"]}')[:12], license=entry['license'],
                     sha256=sha256(read_regular(target / 'SKILL.md', 1_000_000)).hexdigest())
        skill.pop('delivery', None)
        if entry.get('delivery') == 'reference':
            skill['delivery'] = 'reference'
        record['skills'][skill_id] = entry
        record['history'].append(entry)
        _write_json(project.path('skills', _LOCK), record)
        project_skills._commit(project, data, f'roll back skill {skill_id}')
    return {'status': 'rolled-back', 'skill': skill_id, 'version': skill['version'], 'sha256': entry['sha256'],
            'replaced': current['sha256']}


def author(project, skill_id, content, employee):
    """A skill written for this project; it passes the same review as any upstream skill."""
    sid = _match(_ID, skill_id, 'skill id').group()
    if not isinstance(content, str) or not content.strip() or len(content.encode('utf-8', 'surrogatepass')) > CONTENT_LIMIT:
        raise SkillError(f'content must be the SKILL.md text, at most {CONTENT_LIMIT} bytes')
    problem = skill_policy.format_problem(content.removeprefix('\ufeff'))
    if problem:  # the author can fix this at once; it is not a question for the founder
        raise SkillError(f'{problem}. Start SKILL.md with these four lines and send it again:\n'
                         f'---\nname: {sid}\ndescription: <one line saying when to use it>\n---')
    data, source = project_skills.load(project), f'project {project.id}'
    _employee(data, employee)
    current = lock(project)['skills'].get(sid)
    if sid in data['skills'] and (current is None or current['source'] != source):
        raise SkillError(f'skill id {sid} is already used by another source')
    if _fingerprint(content.encode('utf-8', 'replace')) in _upstream(project):
        raise SkillError('that is the text of an upstream skill: it cannot be authored as the project\'s own. '
                         'Write an original method, or leave the upstream skill to the founder')
    with _staging(project) as work:
        folder = work / 'skill'
        folder.mkdir(mode=0o700)
        try:
            (folder / 'SKILL.md').write_text(content, encoding='utf-8')
        except UnicodeEncodeError:
            raise SkillError('content is not valid text') from None
        return _settle(project, folder, {'skill': sid, 'source': source, 'commit': None, 'employee': employee},
                       skill_policy.review(folder, license_hint='internal'))


# ---------------------------------------------------------------- founder review

def _pending(project, skill_id):
    """(record, files folder, live review); the review is always recomputed from the bytes on disk."""
    _match(_ID, skill_id, 'skill id')
    folder = project.path('skills', 'staging-pending', skill_id)
    try:
        record = json.loads(read_regular(folder / 'record.json', 20_000), object_pairs_hook=_unique)
        valid = (record['skill'] == skill_id and isinstance(record['employee'], str) and isinstance(record['sha256'], str)
                 and (_COMMIT.match(record['commit']) and _REPO.match(record['source']) if record['commit'] is not None
                      else record['source'] == f'project {project.id}'))
    except FileNotFoundError:
        raise SkillError('no skill with that id is waiting for approval') from None
    except (OSError, ValueError, KeyError, TypeError):
        valid = False
    if not valid:
        raise SkillError('the record of that pending skill is not valid')
    files = folder / 'files'
    return record, files, skill_policy.review(files, license_hint='internal' if record['commit'] is None else None,
                                              reference=record.get('delivery') == 'reference')


def _approval(record, review):
    """What the founder approves: who gets which content, from where, under which licence."""
    return sha256(_encode({**{k: record[k] for k in ('skill', 'source', 'commit', 'employee')},
                           'license': review['license'], 'sha256': review['sha256']})).hexdigest()


def pending(project):
    """Every acquisition that waits for the founder, with its complete findings."""
    base = project.path('skills', 'staging-pending')
    rows = []
    for name in sorted(p.name for p in base.iterdir()) if base.is_dir() else ():
        if not _ID.match(name):
            continue
        try:
            record, files, review = _pending(project, name)
        except SkillError as error:
            rows.append({'skill': name, 'status': 'invalid', 'reason': str(error)})
            continue
        rows.append({'status': 'pending' if review['sha256'] == record['sha256'] else 'changed',
                     **{k: record[k] for k in ('skill', 'source', 'commit', 'employee')}, 'folder': str(files),
                     'approval': _approval(record, review),
                     'provenance': 'source, commit and employee are what the project\'s staging record says; a session can '
                                   'write it, so check them before approving',
                     **{k: review[k] for k in ('verdict', 'license', 'sha256', 'files', 'findings')}})
    return rows


def _approval_folder(project, create):
    """Founder folder of the skill approvals; projects refuses it to anything inside a session."""
    from . import projects
    return _locked_directory(Path(projects.founder_dir(project.workspace())) / 'approvals' / project.id / 'skills',
                             exclusive=create, create=create)


def approve_pending(project, skill_id, *, approval=None, sha256=None):
    """Founder only, outside the session: the approval is written to the founder folder before the install.
    approval is the value pending() listed; sha256 (content only) stays for the current launcher."""
    if approval is None and sha256 is None:
        raise SkillError('approve with the value shown in the list of pending skills')
    record, files, review = _pending(project, skill_id)
    if review['verdict'] == 'reject':
        raise SkillError('the policy rejects this skill; it cannot be approved')
    if review['sha256'] != record['sha256'] or sha256 not in (None, record['sha256']):
        raise SkillError('the skill changed after it was reviewed; acquire it again')
    if approval is not None and approval != _approval(record, review):
        raise SkillError('the pending skill is not the one that was listed; list the pending skills again')
    _employee(project_skills.load(project), record['employee'])
    decision = {'version': 1, 'project': project.id, 'skill': skill_id, 'sha256': review['sha256'], 'source': record['source'],
                'commit': record['commit'], 'employee': record['employee'], 'license': review['license'],
                'approval': _approval(record, review), 'approved_at': _now()}
    with _approval_folder(project, True) as handle:
        _replace_private_record(handle, f'{skill_id}.json', _encode(decision))
    entry = {k: record[k] for k in ('skill', 'source', 'commit', 'employee', 'delivery') if k in record}
    entry.update(license=review['license'], sha256=review['sha256'], verdict=review['verdict'], at=record.get('at'),
                 approved_at=decision['approved_at'])
    entry = _install(project, files, entry, record['employee'])
    shutil.rmtree(files.parent, ignore_errors=True)
    return _outcome('installed', entry, review)


def _approved(project, skill_id):
    """Tree digest the founder approved for that skill, or None (also when the record cannot be read here)."""
    try:
        with _approval_folder(project, False) as handle:
            fd = os.open(f'{skill_id}.json', os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=handle)
            with os.fdopen(fd, 'rb') as stream:
                data = json.loads(stream.read(20_000), object_pairs_hook=_unique)
        return data['sha256'] if data['project'] == project.id and data['skill'] == skill_id else None
    except (OSError, ValueError, KeyError, TypeError):
        return None


def audit(project):
    """skill id -> 'verified' or the reason it is not. Project files are writable by the session, so neither the
    registry nor the lock is believed: the content is reviewed again and doubtful content needs the founder record.
    That record is not readable from inside a session, where an approved doubtful skill shows as 'needs-review'."""
    data = project_skills.load(project)
    master, out, record = company.load()['skills'], {}, lock(project)['skills']
    for sid, result in company.verify_skills(data, project.root).items():
        out[sid] = result['status']
        skill = data['skills'][sid]
        if out[sid] != 'verified' or master.get(sid, {}).get('sha256') == skill['sha256']:
            continue
        if skill['path'] != f'skills/files/{project_skills._safe(sid)}/SKILL.md':
            out[sid] = 'misplaced'
            continue
        review = skill_policy.review(project.path('skills', 'files', project_skills._safe(sid)),
                                     license_hint='internal' if skill['license'] == 'internal' else None,
                                     reference=skill.get('delivery') == 'reference' and bool(record.get(sid, {}).get('commit')))
        if review['verdict'] == 'reject':
            out[sid] = 'rejected'
        elif review['verdict'] == 'needs-review' and _approved(project, sid) != review['sha256']:
            out[sid] = 'needs-review'
    return out


# ---------------------------------------------------------------- session tool

_ACTIONS = {'search': ({'competency'}, set()), 'acquire': ({'source', 'employee'}, {'skill', 'ref'}),
            'author': ({'skill', 'content', 'employee'}, set()), 'status': (set(), set())}


def tool(project, request, *, bridge=None):
    """The MCP tool company_skills. It can never approve: a pending skill waits for the founder's own command."""
    action = request.get('action') if isinstance(request, dict) else None
    if not isinstance(action, str) or action not in _ACTIONS:
        raise SkillError(f'action must be one of {sorted(_ACTIONS)}')
    required, optional = _ACTIONS[action]
    given = {k for k in request if k != 'action'}
    if not required <= given <= required | optional:
        raise SkillError(f'{action} needs {sorted(required)} and accepts {sorted(optional)}')
    if action == 'search':
        return search(project, request['competency'], bridge=bridge)
    if action == 'acquire':
        return acquire(project, request['source'], request.get('skill'), request['employee'], bridge=bridge, ref=request.get('ref'))
    if action == 'author':
        return author(project, request['skill'], request['content'], request['employee'])
    data, states = project_skills.load(project), audit(project)
    return {'skills': [{'skill': sid, 'status': states[sid], 'version': skill['version'], 'license': skill['license'],
                        'employees': [p['id'] for p in company.staff(data) if sid in p['skills']]}
                       for sid, skill in data['skills'].items()],
            'pending': [{k: row.get(k) for k in ('skill', 'status', 'source', 'employee', 'verdict')} for row in pending(project)]}
