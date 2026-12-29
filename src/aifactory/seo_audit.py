"""Deterministic on-page SEO checks for a local MVP page (Marketing / SEO Specialist).

Method and finding IDs follow the deterministic subset of claude-seo's seo-page skill
(https://github.com/AgriciDaniel/claude-seo, MIT, reviewed at commit
f599db7b1f4dbc3208ae0991792fc4b52181290a). Reimplemented locally: no network, no scripts,
no paid data. Lengths are display-truncation heuristics, not Google limits.
"""

from html.parser import HTMLParser
import json

SOURCE = {'project': 'AgriciDaniel/claude-seo', 'commit': 'f599db7b1f4dbc3208ae0991792fc4b52181290a',
          'skill': 'skills/seo-page/SKILL.md', 'license': 'MIT'}
_SEVERITY = {'missing-title': 'high', 'missing-meta-description': 'high', 'missing-h1': 'high',
             'missing-doctype': 'medium', 'missing-charset': 'medium', 'missing-lang': 'medium',
             'missing-viewport': 'medium', 'multiple-h1': 'low', 'title-too-short': 'low', 'title-too-long': 'low',
             'meta-description-too-long': 'low', 'images-missing-alt': 'medium', 'links-without-text': 'low',
             'missing-open-graph': 'low', 'invalid-jsonld': 'medium', 'placeholder-text': 'medium', 'thin-content': 'low'}


class _Page(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title, self.meta, self.h1, self.lang, self.charset = None, {}, 0, None, False
        self.images_no_alt, self.empty_links, self.jsonld, self.words = 0, 0, [], 0
        self._stack, self._link_text, self._buffer = [], None, []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self._stack.append(tag)
        if tag == 'html':
            self.lang = a.get('lang')
        elif tag == 'meta':
            if 'charset' in a:
                self.charset = True
            key = a.get('name') or a.get('property')
            if key:
                self.meta[key.lower()] = a.get('content') or ''
        elif tag == 'h1':
            self.h1 += 1
        elif tag == 'img' and not a.get('alt'):
            self.images_no_alt += 1
        elif tag == 'a':
            self._link_text = ''
        elif tag == 'script' and a.get('type') == 'application/ld+json':
            self._buffer = []

    def handle_endtag(self, tag):
        if tag == 'a' and self._link_text is not None:
            self.empty_links += not self._link_text.strip()
            self._link_text = None
        if tag == 'script' and self._buffer is not None and self._stack and self._stack[-1] == 'script':
            text = ''.join(self._buffer).strip()
            if text:
                self.jsonld.append(text)
            self._buffer = []
        if self._stack:
            self._stack.pop()

    def handle_data(self, data):
        parent = self._stack[-1] if self._stack else ''
        if parent == 'title':
            self.title = (self.title or '') + data
        elif parent == 'script':
            self._buffer.append(data)
        elif parent != 'style':
            self.words += len(data.split())
        if self._link_text is not None:
            self._link_text += data


def audit(html):
    page = _Page()
    page.feed(html)
    title = (page.title or '').strip()
    description = page.meta.get('description', '').strip()
    found = []
    if not html.lstrip().lower().startswith('<!doctype html'):
        found.append(('missing-doctype', 'no <!doctype html>'))
    if not page.charset:
        found.append(('missing-charset', 'no <meta charset>'))
    if not page.lang:
        found.append(('missing-lang', 'no lang on <html>'))
    if 'viewport' not in page.meta:
        found.append(('missing-viewport', 'no viewport meta'))
    if not title:
        found.append(('missing-title', 'no <title>'))
    elif len(title) < 30:
        found.append(('title-too-short', f'{len(title)} characters (30-60 recommended)'))
    elif len(title) > 60:
        found.append(('title-too-long', f'{len(title)} characters; may be truncated in results'))
    if not description:
        found.append(('missing-meta-description', 'no meta description'))
    elif len(description) > 160:
        found.append(('meta-description-too-long', f'{len(description)} characters; may be truncated'))
    if page.h1 == 0:
        found.append(('missing-h1', 'no <h1>'))
    elif page.h1 > 1:
        found.append(('multiple-h1', f'{page.h1} <h1> elements'))
    if page.images_no_alt:
        found.append(('images-missing-alt', f'{page.images_no_alt} images without alt'))
    if page.empty_links:
        found.append(('links-without-text', f'{page.empty_links} links without text'))
    if 'og:title' not in page.meta or 'og:description' not in page.meta:
        found.append(('missing-open-graph', 'og:title/og:description absent'))
    for block in page.jsonld:
        try:
            json.loads(block)
        except ValueError:
            found.append(('invalid-jsonld', 'JSON-LD block does not parse'))
    if any(token in html.lower() for token in ('lorem ipsum', 'todo:', 'placeholder text')):
        found.append(('placeholder-text', 'placeholder text present'))
    if page.words < 80:
        found.append(('thin-content', f'{page.words} visible words (MVP tool page; judge in context)'))
    findings = [{'id': fid, 'severity': _SEVERITY[fid], 'evidence': ev} for fid, ev in found]
    penalty = {'high': 20, 'medium': 8, 'low': 3}
    score = max(0, 100 - sum(penalty[f['severity']] for f in findings))
    return {'source': SOURCE, 'score': score, 'facts': {'title_length': len(title), 'description_length': len(description),
            'h1': page.h1, 'lang': page.lang, 'visible_words': page.words, 'jsonld_blocks': len(page.jsonld)},
            'findings': findings, 'not_checked': ['canonical', 'robots headers', 'Core Web Vitals', 'SERP data']}
