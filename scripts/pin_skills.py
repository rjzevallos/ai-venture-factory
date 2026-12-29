#!/usr/bin/env python3
"""Record in config/company.json the SHA-256 of the skill texts of this repository, after you changed and reviewed them.

usage: python3 scripts/pin_skills.py [--check]        --check only says if something is not recorded (exit code 1)
"""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / 'config' / 'company.json'


def main(argv):
    if argv not in ([], ['--check']):
        sys.exit(__doc__)
    data, changed = json.loads(REGISTRY.read_text(encoding='utf-8')), []
    for name, skill in data['skills'].items():
        digest = sha256((ROOT / skill['path']).read_bytes()).hexdigest()
        if skill.get('sha256') != digest:
            skill['sha256'] = digest
            changed.append(name)
    print('\n'.join(f'changed: {name}' for name in changed) or f'{len(data["skills"])} skills, all recorded')
    if changed and not argv:
        REGISTRY.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    return 1 if changed and argv else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
