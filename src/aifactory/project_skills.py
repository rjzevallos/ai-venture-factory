"""Per-project, versioned copy of the company's master skill catalog.

The master catalog (config/company.json + pinned SKILL.md files) is a read-only template: a project
gets its own copy of every verified skill and of the employee registry. Changes and hires apply only
to that copy and add a new version; other projects and the master never change.
"""

from datetime import datetime, timezone
from hashlib import sha256
import json
import shutil

from . import company, venture

_REGISTRY = ('skills', 'company.json')
_VERSIONS = ('skills', 'versions.json')


def _now():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def _safe(skill_id):
    return skill_id.replace('/', '__')


def snapshot(project, catalog=None, *, portable=False):
    """Copy verified master skills into the project; never writes the master catalog."""
    root = company.ROOT
    master_path = catalog or (root / 'config' / 'company.json')
    data = None
    if data is None:
        master_raw = master_path.read_bytes()
        data = company.load(root, master_path)
    else:
        company.validate(data)
        master_raw = json.dumps(data, sort_keys=True).encode()
    verified = company.verify_skills(data, root)
    skipped = {}
    for sid, skill in list(data['skills'].items()):
        if verified[sid]['status'] != 'verified':
            skipped[sid] = verified[sid]['status']
            continue
        folder = project.path('skills', 'files', _safe(sid))
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(company._resolve(skill['path'], root), folder / 'SKILL.md')
        skill['path'] = f'skills/files/{_safe(sid)}/SKILL.md'
        if skill.get('license_path') and company._resolve(skill['license_path'], root).is_file():
            shutil.copyfile(company._resolve(skill['license_path'], root), folder / 'LICENSE')
            skill['license_path'] = f'skills/files/{_safe(sid)}/LICENSE'
    if skipped:
        raise company.CompanyError(f'master skills not verified, project not created: {sorted(skipped)}')
    data['project'] = project.id
    project.path(*_REGISTRY).write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n')
    _versions(project, [{'version': 1, 'created_at': _now(), 'change': 'snapshot of master catalog',
                         'master_sha256': sha256(master_raw).hexdigest()}])
    company.validate(load(project))
    return data


def load(project):
    data = company.load(project.root, project.path(*_REGISTRY))
    if data.get('project') != project.id:
        raise company.CompanyError('skill registry belongs to another project')
    return data


def versions(project):
    return json.loads(project.path(*_VERSIONS).read_text())


def _versions(project, rows):
    venture._write(project.path(*_VERSIONS), json.dumps(rows, indent=2) + '\n')


def _commit(project, data, change):
    company.validate(data)
    # Atomic: the workflow server reads this registry while the session changes it.
    venture._write(project.path(*_REGISTRY), json.dumps(data, indent=2, ensure_ascii=False) + '\n')
    rows = versions(project)
    rows.append({'version': rows[-1]['version'] + 1, 'created_at': _now(), 'change': change,
                 'registry_sha256': sha256(project.path(*_REGISTRY).read_bytes()).hexdigest()})
    _versions(project, rows)
    return rows[-1]


def update_skill(project, skill_id, content, *, version):
    """Project-only edit of one skill; re-pins its digest in this project's registry."""
    data = load(project)
    if skill_id not in data['skills']:
        raise company.CompanyError(f'unknown skill {skill_id}')
    path = project.path('skills', 'files', _safe(skill_id), 'SKILL.md')
    path.write_text(content)
    data['skills'][skill_id].update(version=str(version), sha256=sha256(path.read_bytes()).hexdigest(),
                                    source=f'project {project.id} edit of {data["skills"][skill_id]["source"]}')
    return _commit(project, data, f'update {skill_id} to {version}')


def hire(project, employee):
    """Project-only hire: the employee exists in this project's registry only."""
    data = load(project)
    if any(e['id'] == employee['id'] for e in data['employees']):
        raise company.CompanyError(f'{employee["id"]} already employed')
    data['employees'].append(employee)
    return _commit(project, data, f'hire {employee["id"]}')
