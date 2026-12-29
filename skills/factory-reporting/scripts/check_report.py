#!/usr/bin/env python3
"""Check that one HTML report can travel alone and has no loose ends.

usage: check_report.py report.html

Problems (exit code 1): resources from the network, missing local files, broken anchors, pictures without alternative text,
no language, title or viewport, filler text. Warnings: wide tables without a scrolling container, private-looking paths.
"""
from html.parser import HTMLParser
from pathlib import Path
import re
import sys
from urllib.parse import unquote, urlsplit

LOADS = {'src', 'poster', 'data', 'background'}  # attributes that load a file in any element; `href` only in the elements below
LINKED = {'image', 'use', 'feimage'}
SECRET = re.compile(r'-----BEGIN [A-Z ]*PRIVATE KEY|\b(?:sk|ghp|gho|xox[abp]|glpat)[-_][A-Za-z0-9_-]{16,}|\bAKIA[0-9A-Z]{16}\b|\bAIza[0-9A-Za-z_-]{30,}')
FILLER = re.compile(r'(?i:lorem ipsum|your company name|insert .{1,30} here)|\b(?:REPLACE|TODO|TBD|XXX+)\b')


class Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.loads, self.anchors, self.ids, self.problems, self.warnings = [], [], set(), [], []
        self.lang = self.viewport = False
        self.title, self.text, self.stack, self.style, self.code = '', [], [], [], []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if a.get('id'):
            self.ids.add(a['id'])
        if tag == 'html':
            self.lang = bool(a.get('lang'))
        if tag == 'meta' and a.get('name') == 'viewport':
            self.viewport = True
        if tag == 'a' and (a.get('href') or '').startswith('#'):
            self.anchors.append(a['href'][1:])
        self.loads += [a[k] for k in LOADS & set(a) if a[k] and not (k == 'data' and tag != 'object')]
        self.loads += [part.split()[0] for part in (a.get('srcset') or '').split(',') if part.strip()]
        self.style.append(a.get('style') or '')
        if tag in LINKED or (tag == 'link' and re.search(r'stylesheet|icon|preload|manifest', a.get('rel') or '')):
            self.loads += [a[k] for k in ('href', 'xlink:href') if a.get(k)]
        if tag == 'img' and 'alt' not in a:
            self.problems.append(f'picture without alternative text: {(a.get("src") or "")[:60]}')
        if tag == 'table' and not any('scroll' in c or 'overflow' in c for c in self.stack):
            self.warnings.append('table without a scrolling container: it may overflow on a phone')
        if tag not in ('meta', 'link', 'img', 'br', 'hr', 'input', 'source', 'col', 'embed', 'wbr'):
            self.stack.append(f'{tag} {a.get("class") or ""} {a.get("style") or ""}')

    def handle_endtag(self, tag):
        for n in range(len(self.stack) - 1, -1, -1):
            if self.stack[n].split(' ', 1)[0] == tag:
                del self.stack[n:]
                break

    def handle_data(self, data):
        inside = self.stack[-1].split(' ', 1)[0] if self.stack else ''
        if inside == 'title':
            self.title += data
        if inside == 'style':
            self.style.append(data)
        elif inside == 'script':
            self.code.append(data)
        else:
            self.text.append(data)


def check(path):
    page = Page()
    page.feed(path.read_text(encoding='utf-8'))
    page.loads += re.findall(r'(?:url\(\s*|@import\s+)["\']?([^"\')\s;]+)', ' '.join(page.style))
    problems = page.problems
    for name, ok in (('lang on <html>', page.lang), ('a title', page.title.strip()), ('a viewport', page.viewport)):
        if not ok:
            problems.append(f'it has no {name}')
    for target in page.loads:
        parts = urlsplit(target)
        if parts.scheme in ('http', 'https') or target.startswith('//'):
            problems.append(f'loaded from the network: {target[:80]}')
        elif parts.path.startswith('/') and parts.scheme not in ('data', 'blob'):
            problems.append(f'absolute path, it only works on one computer: {target[:80]}')
        elif parts.scheme not in ('data', 'blob') and not target.startswith('#') and not (path.parent / unquote(parts.path)).is_file():
            problems.append(f'missing file: {target[:80]}')
    problems += [f'broken anchor: #{a}' for a in page.anchors if a and a not in page.ids]
    text = ' '.join(page.text) + ' ' + page.title
    problems += [f'filler text: {m}' for m in sorted({m.group(0) for m in FILLER.finditer(text)})]
    code = ' '.join(page.code)
    if re.search(r'\bfetch\s*\(|XMLHttpRequest|WebSocket|EventSource|sendBeacon|\bimport\s*\(|https?://', code):
        problems.append('a script of the page uses the network')
    problems += ['it contains what looks like a credential'] if SECRET.search(text + code) else []
    page.warnings += [f'private-looking path: {m}' for m in sorted(set(re.findall(r'(?:/(?:home|Users)/|C:\\Users\\)[^\s/\\<]+', text)))]
    return problems, sorted(set(page.warnings))


def main(argv):
    if argv[:1] in (['-h'], ['--help']):
        print(__doc__)
        return 0
    if len(argv) != 1:
        sys.exit(__doc__)
    try:
        problems, warnings = check(Path(argv[0]))
    except (OSError, UnicodeError) as error:
        sys.exit(f'check_report.py: {error}')
    for kind, rows in (('PROBLEM', problems), ('warning', warnings)):
        for row in rows:
            print(f'{kind}: {row}')
    print(f'{len(problems)} problems, {len(warnings)} warnings')
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
