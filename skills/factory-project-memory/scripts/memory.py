#!/usr/bin/env python3
"""Notes of one project in .factory/memory.jsonl of the current folder. Nothing is read or written anywhere else.

usage: memory.py save TITLE [--topic TOPIC] < text
       memory.py search WORDS
       memory.py list
"""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sys

SECRET = re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY|\b(?:sk|ghp|gho|xox[abp]|glpat)[-_][A-Za-z0-9_-]{16,}|\bgithub_pat_\w{20,}|\bAKIA[0-9A-Z]{16}\b|'
                    r'\beyJ[\w-]{8,}\.[\w-]{8,}\.[\w-]{8,}|://[^/\s:@]+:[^/\s@]+@|\bAIza[0-9A-Za-z_-]{30,}|'
                    r'(?i:(?:password|passwd|api[_-]?key|secret|token|access[_-]?key)[\w-]{0,30}["\']?\s*[:=]\s*["\']?[^\s"\']{8,})')
MAX = 8_000


def store():
    folder = Path.cwd() / '.factory'
    path = folder / 'memory.jsonl'
    if folder.is_symlink() or path.is_symlink():
        raise ValueError('the memory of a project cannot be a link to another place')
    return path


def read(path):
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding='utf-8').splitlines() if line.strip()]


def current(notes):
    """Newest first, and only the last note of each topic."""
    seen, out = set(), []
    for note in reversed(notes):
        if note['topic'] is None or note['topic'] not in seen:
            out.append(note)
            seen.add(note['topic'])
    return out


def save(title, topic, text):
    if not title.strip() or not text.strip():
        raise ValueError('a note needs a title and a text (on standard input)')
    if len(text) > MAX:
        raise ValueError(f'a note is one fact: keep it under {MAX} characters')
    if SECRET.search(title) or SECRET.search(text):
        raise ValueError('this looks like a credential and was not saved')
    path = store()
    path.parent.mkdir(mode=0o700, exist_ok=True)
    note = {'id': len(read(path)) + 1, 'at': datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M'), 'topic': topic, 'title': title.strip(), 'text': text.strip()}
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600), 'a', encoding='utf-8') as out:
        out.write(json.dumps(note, ensure_ascii=False) + '\n')
    return note


def search(words):
    terms = words.lower().split()
    found = [(sum(t in f'{n["title"]} {n["topic"] or ""} {n["text"]}'.lower() for t in terms), n) for n in current(read(store()))]
    return [n for hits, n in sorted((f for f in found if f[0]), key=lambda f: -f[0])][:10]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    q = sub.add_parser('save'); q.add_argument('title'); q.add_argument('--topic')
    q = sub.add_parser('search'); q.add_argument('words')
    sub.add_parser('list')
    opts = parser.parse_args(argv)
    try:
        if opts.command == 'save':
            print(f'saved note {save(opts.title, opts.topic, sys.stdin.read())["id"]}')
        else:
            notes = search(opts.words) if opts.command == 'search' else current(read(store()))
            for n in notes:
                print(f'[{n["id"]}] {n["at"]}  {n["title"]}' + (f'  ({n["topic"]})' if n['topic'] else ''))
                if opts.command == 'search':
                    print('    ' + n['text'].replace('\n', '\n    '))
            if not notes:
                print('no notes')
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(f'memory.py: {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
