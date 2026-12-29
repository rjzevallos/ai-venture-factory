#!/usr/bin/env python3
"""Rank GitHub repositories by their real stars, as the API reports them now.

usage: rank_repos.py owner/repo [owner/repo ...] [--json]

Only reads public data. GITHUB_TOKEN is used if it is set and is never printed. Exit code 1 when any answer is missing.
"""
import json
import os
import re
import sys
import urllib.error
import urllib.request

API = 'https://api.github.com/repos/'


def read(repo, opener=urllib.request.urlopen):
    headers = {'Accept': 'application/vnd.github+json', 'User-Agent': 'factory-skill-discovery'}
    if os.environ.get('GITHUB_TOKEN'):
        headers['Authorization'] = 'Bearer ' + os.environ['GITHUB_TOKEN']
    try:
        with opener(urllib.request.Request(API + repo, headers=headers), timeout=15) as reply:
            data = json.load(reply)
    except urllib.error.HTTPError as error:
        why = {403: 'limit of requests reached', 429: 'limit of requests reached', 404: 'not found'}.get(error.code, f'HTTP {error.code}')
        return {'repository': repo, 'stars': None, 'problem': why}
    except (OSError, ValueError):
        return {'repository': repo, 'stars': None, 'problem': 'no answer'}
    return {'repository': data['full_name'], 'stars': data['stargazers_count'], 'licence': (data.get('license') or {}).get('spdx_id') or 'none',
            'pushed': (data.get('pushed_at') or '')[:10], 'archived': bool(data.get('archived')), 'problem': None}


def main(argv):
    if argv[:1] in (['-h'], ['--help']):
        print(__doc__)
        return 0
    if not argv:
        sys.exit(__doc__)
    names = [a.removeprefix('https://github.com/').removesuffix('.git').strip('/') for a in argv if a != '--json']
    bad = [n for n in names if not re.fullmatch(r'[\w.-]{1,100}/[\w.-]{1,100}', n)]
    if bad:
        sys.exit(f'not owner/repo: {", ".join(bad)}')
    rows = sorted((read(n) for n in dict.fromkeys(names)), key=lambda r: -1 if r['stars'] is None else r['stars'], reverse=True)
    if '--json' in argv:
        print(json.dumps(rows, indent=2))
    else:
        for r in rows:
            print(f'{"?" if r["stars"] is None else r["stars"]:>8}  {r["repository"]:<48}' +
                  (f'UNKNOWN: {r["problem"]}' if r['problem'] else f'{r["licence"]:<14}{r["pushed"]}{"  ARCHIVED" if r["archived"] else ""}'))
    missing = sum(r['stars'] is None for r in rows)
    if missing:
        print(f'INCOMPLETE ranking: {missing} of {len(rows)} without data', file=sys.stderr)
    return 1 if missing else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
