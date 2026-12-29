#!/usr/bin/env python3
"""Check the documentation: links and anchors that exist, commands that exist, and nothing private.

usage: python3 scripts/check_docs.py

Every `aifactory ...` in a code block or between backticks is compared with the real command line. External addresses are not opened.
"""
import contextlib
import io
from pathlib import Path
import re
import shlex
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
SKIP = {'node_modules', '.git', 'dist', 'fixtures', '.venv'}
PRIVATE = re.compile(r'/(?:home)/(?!you\b|user\b|\.)[a-z]\w+|/(?:Users)/[A-Za-z]\w+|C:\\Users\\\w+|\bsk-(?:ant|proj)-\w{8,}|\bgh[pousr]_\w{20,}|-----BEGIN [A-Z ]*PRIVATE KEY')


def anchors(text):
    """The anchors GitHub gives to the headings of a file."""
    out = set(re.findall(r'<a (?:id|name)="([^"]+)"', text))
    for title in re.findall(r'^#{1,6} +(.+?) *#*$', re.sub(r'```.*?```', '', text, flags=re.S), re.M):
        plain = re.sub(r'!?\[([^\]]*)\]\([^)]*\)', r'\1', title)
        out.add(re.sub(r'[^\w\- ]', '', plain.lower()).replace(' ', '-'))
    return out


def links(path, text):
    body = re.sub(r'```.*?```', '', text, flags=re.S)
    for target in re.findall(r'\]\(([^)\s]+)(?: "[^"]*")?\)', body) + re.findall(r'(?:src|href)="([^"]+)"', body):
        if re.match(r'[a-z][a-z0-9+.-]*:', target):
            continue
        name, _, anchor = target.partition('#')
        file = (path.parent / name).resolve() if name else path
        if not file.exists():
            yield f'broken link {target}'
        elif anchor and file.suffix == '.md' and anchor.lower() not in anchors(file.read_text(encoding='utf-8')):
            yield f'broken anchor {target}'


def commands(text):
    """Every documented command of the factory has to be accepted by the real parser, up to running it."""
    from aifactory import cli
    blocks = re.findall(r'^```(?:bash|sh|console|text)?\n(.*?)^```', text, re.S | re.M)
    lines = [line.strip().removeprefix('$ ') for block in blocks for line in block.split('\n')]
    lines += [m for m in re.findall(r'`(aifactory [^`\n]+)`', text)]
    for line in lines:
        if not re.match(r'aifactory(?: |$)', line) or '...' in line:
            continue
        try:
            words = shlex.split(line, comments=True)[1:]
        except ValueError:
            yield f'command not understood: {line}'
            continue
        words = [re.sub(r'<[^>]+>', 'x', w) for w in words]
        try:
            with contextlib.redirect_stderr(io.StringIO()) as error, contextlib.redirect_stdout(io.StringIO()):
                cli.parser().parse_args(words)
        except SystemExit as stop:
            if stop.code:
                yield f'no such command: {line} ({error.getvalue().strip().splitlines()[-1][:120]})'


def main():
    bad = files = 0
    for path in sorted(p for p in ROOT.rglob('*.md') if not SKIP & set(p.relative_to(ROOT).parts)):
        files += 1
        text = path.read_text(encoding='utf-8')
        found = [*links(path, text), *commands(text), *(f'private-looking text {m.group(0)}' for m in PRIVATE.finditer(text))]
        for problem in found:
            print(f'{path.relative_to(ROOT)}: {problem}')
        bad += len(found)
    print(f'{files} documents, {bad} problems')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
