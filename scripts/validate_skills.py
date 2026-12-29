#!/usr/bin/env python3
"""Check every skill of a folder against the Agent Skills specification (agentskills.io) and the rules of this repository.

usage: python3 scripts/validate_skills.py [skills]

Standard: folder and name match, name and description limits, only the standard front matter fields, SKILL.md under 500 lines.
Repository: a licence, a version, the sections a reader looks for, links that exist, scripts that start and explain themselves.
"""
from pathlib import Path
import re
import subprocess
import sys

FIELDS = {'name', 'description', 'license', 'compatibility', 'metadata', 'allowed-tools'}
SECTIONS = ('## Inputs', '## Output', '## Acceptance criteria', '## Example')


def front_matter(text):
    """The small part of YAML the specification needs: `key: value` and one level of indentation."""
    match = re.match(r'---\n(.*?)\n---\n', text, re.S)
    if not match:
        raise ValueError('it does not start with front matter between --- lines')
    out, parent = {}, None
    for line in match[1].split('\n'):
        row = re.fullmatch(r'( *)([A-Za-z-]+):(?: +(.*))?', line)
        if not row:
            raise ValueError(f'front matter line not understood: {line!r}')
        value = (row[3] or '').strip()
        if re.fullmatch(r'"[^"\\]*"', value):
            value = value[1:-1]
        elif re.search(r''': |:$|\s#|^[\[\]{}&*!|>%@`"',#]|^[-?](?: |$)''', value):
            raise ValueError(f'{row[2]}: quote this value, YAML would read it in another way')
        if row[1]:
            if not isinstance(out.get(parent), dict):
                raise ValueError(f'unexpected indentation: {line!r}')
            if row[2] in out[parent]:
                raise ValueError(f'{parent}.{row[2]} appears twice')
            out[parent][row[2]] = value
        else:
            parent = row[2]
            if parent in out:
                raise ValueError(f'{parent} appears twice')
            out[parent] = value if value else {}
    return out


def check(folder):
    problems = []
    path = folder / 'SKILL.md'
    if not path.is_file():
        return ['there is no SKILL.md']
    text = path.read_text(encoding='utf-8')
    try:
        data = front_matter(text)
    except ValueError as error:
        return [str(error)]
    name, description = data.get('name', ''), data.get('description', '')
    if name != folder.name:
        problems.append(f'name {name!r} is not the name of the folder')
    if not re.fullmatch(r'(?!.*--)[a-z0-9]([a-z0-9-]{0,62}[a-z0-9])?', name if isinstance(name, str) else ''):
        problems.append('name: 1-64 lower-case letters, digits and single hyphens')
    if not isinstance(description, str) or not 1 <= len(description) <= 1024:
        problems.append('description: 1-1024 characters')
    elif 'Use ' not in description:
        problems.append('description: say when to use it')
    problems += [f'{field}: write a text' for field in FIELDS & set(data) - {'metadata'} if not isinstance(data[field], str)]
    if len(data.get('compatibility') or '') > 500:
        problems.append('compatibility: at most 500 characters')
    if set(data) - FIELDS:
        problems.append(f'fields outside the standard: {", ".join(sorted(set(data) - FIELDS))}')
    if not data.get('license') or not (data.get('metadata') or {}).get('version'):
        problems.append('license and metadata.version are needed here')
    if text.count('\n') >= 500:
        problems.append('SKILL.md has 500 lines or more: move detail to references/')
    problems += [f'section missing: {s}' for s in SECTIONS if f'\n{s}' not in text]
    for item in sorted(p for p in folder.rglob('*') if '__pycache__' not in p.parts):
        if item.is_symlink():
            problems.append(f'{item.name}: symbolic link')
        elif item.suffix == '.md':
            body = item.read_text(encoding='utf-8')
            if item != path and body.startswith('---\n'):
                try:
                    front_matter(body)
                except ValueError as error:
                    problems.append(f'{item.name}: {error}')
            named = [(link, item.parent) for link in re.findall(r'\]\((?!https?://|#|mailto:)([^)\s]+)\)', body) + re.findall(r'^\[[^\]]+\]:\s*(?!https?://|#)(\S+)', body, re.M)]
            named += [(name, folder) for name in re.findall(r'(?<![\w/*])((?:scripts|references|assets)/[\w./-]*\w)', body)]
            for link, base in dict.fromkeys(named):
                target = (base / link.split('#')[0]).resolve()
                if not target.is_relative_to(folder.resolve()) or not target.exists():
                    problems.append(f'{item.name}: broken link {link}')
        elif item.suffix == '.py':
            done = subprocess.run([sys.executable, '-I', '-B', str(item), '--help'], capture_output=True, text=True, timeout=20, check=False)
            if done.returncode or 'usage' not in done.stdout.lower():
                problems.append(f'{item.name}: --help has to explain its usage and finish without error')
        if item.is_file() and item.parent.name == 'scripts' and item.suffix != '.py':
            problems.append(f'{item.name}: scripts are written in Python here, so that they work and are checked everywhere')
        if item.is_file() and item.name != 'SKILL.md' and item.name not in text:
            problems.append(f'{item.relative_to(folder)}: SKILL.md never mentions it')
    return problems


def main(argv):
    root = Path(argv[0] if argv else Path(__file__).resolve().parents[1] / 'skills')
    folders = sorted(p for p in root.iterdir() if p.is_dir())
    bad = 0
    for folder in folders:
        problems = check(folder)
        bad += bool(problems)
        print(f'{"ok " if not problems else "BAD"} {folder.name}' + ''.join(f'\n      {p}' for p in problems))
    print(f'{len(folders) - bad} of {len(folders)} skills are valid')
    return 1 if bad or not folders else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
