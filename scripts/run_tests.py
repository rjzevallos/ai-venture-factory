#!/usr/bin/env python3
"""Run the offline test suite in parallel, each part in its own process, and add up the results.

usage: python3 scripts/run_tests.py [-j N] [-v] [module ...]        for example: scripts/run_tests.py test_hr test_cli

No test needs an account, a key, a model or the network. Skipped tests are listed with their reason; they never count as passed.
`python3 -m unittest discover -s tests` runs the same tests one after another (PYTHONPATH=src).
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
PART = 14  # tests in one process: enough to keep the start-up cost small and to spread the slow modules


def parts(modules):
    for module in modules:
        names = re.findall(r'^    def (test_\w+)\(', (ROOT / 'tests' / f'{module}.py').read_text(encoding='utf-8'), re.M)
        count = max(1, round(len(names) / PART))
        for n in range(count):
            yield module, names[n::count] if count > 1 else []


def run(job):
    module, names = job
    argv = [sys.executable, '-B', '-W', 'ignore::ResourceWarning', '-m', 'unittest', '-v', *(f'-k=*.{n}' for n in names), module]
    began = time.monotonic()
    with tempfile.TemporaryDirectory(prefix='aifactory-tests-') as scratch:
        env = {k: v for k, v in os.environ.items() if not k.startswith(('AIFACTORY_', 'FACTORY_', 'ANTHROPIC_', 'CLAUDE'))}
        env |= {'PYTHONPATH': f'{ROOT / "src"}{os.pathsep}{ROOT}{os.pathsep}{ROOT / "tests"}', 'TMPDIR': scratch}
        done = subprocess.run(argv, cwd=ROOT, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, check=False)
    text = done.stdout
    ran = re.search(r'^Ran (\d+) test', text, re.M)
    return {'module': module, 'code': done.returncode, 'ran': int(ran[1]) if ran else 0, 'text': text, 'seconds': time.monotonic() - began,
            'failed': re.findall(r'^(?:FAIL|ERROR): (.+)$', text, re.M) or ([f'{module}: it did not run'] if done.returncode and not ran else []),
            'skipped': re.findall(r"^(.+?) \.\.\. skipped '?(.+?)'?$", text, re.M)}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('modules', nargs='*')
    parser.add_argument('-j', type=int, default=max(2, min(12, (os.cpu_count() or 2) // 2)), help='processes at the same time')
    parser.add_argument('-v', action='store_true', help='show the whole output of what failed')
    opts = parser.parse_args()
    known = sorted((p.stem for p in (ROOT / 'tests').glob('test_*.py')), key=lambda m: -(ROOT / 'tests' / f'{m}.py').stat().st_size)
    unknown = set(opts.modules) - set(known)
    if unknown:
        sys.exit(f'no such module: {", ".join(sorted(unknown))}')
    began = time.monotonic()
    with ThreadPoolExecutor(opts.j) as pool:
        rows = list(pool.map(run, parts(opts.modules or known)))
    for row in rows:
        for name in row['failed']:
            print(f'FAILED   {name}')
        for name, why in row['skipped']:
            print(f'skipped  {name}: {why}')
        if row['failed'] and opts.v:
            print(row['text'])
    failed, skipped, ran = (sum(len(r['failed']) for r in rows), sum(len(r['skipped']) for r in rows), sum(r['ran'] for r in rows))
    print(f'{ran} tests: {ran - failed - skipped} passed, {failed} failed, {skipped} skipped, in {time.monotonic() - began:.0f} s')
    return 1 if failed or any(r['code'] for r in rows) else 0


if __name__ == '__main__':
    sys.exit(main())
