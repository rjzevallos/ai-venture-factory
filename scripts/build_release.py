#!/usr/bin/env python3
"""Build the files of a release in dist/. The same content always gives the same bytes. Nothing is published.

usage: python3 scripts/build_release.py [--out dist] [--no-python]

Three zip files (everything, the skills, the examples), the wheel and the sdist (they need `uv` or the package `build`), and
SHA256SUMS. In a Git clone only committed or staged files are taken; elsewhere, everything except caches and local files.
"""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
import importlib.util
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SKIP = {'.git', 'dist', '__pycache__', 'node_modules', '.venv', '.ruff_cache', 'component.json', 'local.toml', '.env', '.DS_Store'}


def version():
    """Check the program and package versions and return a fixed archive timestamp."""
    cli = re.search(r"^VERSION = '([^']+)'", (ROOT / 'src/aifactory/cli.py').read_text(encoding='utf-8'), re.M)[1]
    package = re.search(r'^version = "([^"]+)"', (ROOT / 'pyproject.toml').read_text(encoding='utf-8'), re.M)[1]
    if cli != package:
        sys.exit(f'the versions do not agree: cli {cli}, pyproject {package}')
    return cli, datetime(2026, 12, 28, tzinfo=timezone.utc)


def files():
    if (ROOT / '.git').exists():
        listed = subprocess.run(['git', '-C', str(ROOT), 'ls-files', '-z'], capture_output=True, text=True, check=True).stdout
        found = [ROOT / name for name in listed.split('\0') if name]
    else:
        found = list(ROOT.rglob('*'))
    return sorted(p for p in found if p.is_file() and not p.is_symlink()
                  and p.name.lower() not in {'changelog.md', 'claude.md'} and not SKIP & set(p.relative_to(ROOT).parts))


def pack(target, rows, date):
    """`rows` are (path, name in the archive)."""
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as out:
        for path, name in sorted(rows, key=lambda r: r[1]):
            info = zipfile.ZipInfo(name, date.timetuple()[:6])
            info.compress_type, info.create_system = zipfile.ZIP_DEFLATED, 3
            info.external_attr = (0o100755 if os.access(path, os.X_OK) else 0o100644) << 16
            out.writestr(info, path.read_bytes())


def python_packages(out, date, taken):
    """Built from a copy with only the listed files, so that nothing else of the folder can enter."""
    if shutil.which('uv'):
        argv = ['uv', 'build', '--quiet']
    elif importlib.util.find_spec('build'):
        argv = [sys.executable, '-m', 'build']
    else:
        sys.exit('the wheel and the sdist need `uv` or the package `build` (or use --no-python)')
    with tempfile.TemporaryDirectory() as scratch:
        copy = Path(scratch) / 'source'
        for path in taken:
            target = copy / path.relative_to(ROOT)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(path, target)
            os.utime(target, (date.timestamp(),) * 2)
        made = Path(scratch) / 'made'
        subprocess.run([*argv, '--sdist', '--wheel', '--out-dir' if argv[0] == 'uv' else '--outdir', str(made), str(copy)], check=True,
                       env={**os.environ, 'SOURCE_DATE_EPOCH': str(int(date.timestamp()))}, stdout=subprocess.DEVNULL)
        for item in sorted(made.iterdir()):
            if item.suffix in ('.whl', '.gz'):
                shutil.copy(item, out / item.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--out', type=Path, default=ROOT / 'dist')
    parser.add_argument('--no-python', action='store_true')
    opts = parser.parse_args()
    number, date = version()
    opts.out.mkdir(parents=True, exist_ok=True)
    if any(opts.out.iterdir()):
        sys.exit(f'{opts.out} is not empty: a release starts from an empty folder')
    taken = files()
    top = f'ai-venture-factory-{number}'
    pack(opts.out / f'ai-venture-factory-v{number}.zip', [(p, f'{top}/{p.relative_to(ROOT)}') for p in taken], date)
    legal = [ROOT / 'LICENSE', ROOT / 'NOTICE', ROOT / 'THIRD_PARTY_NOTICES.md']
    for name in ('skills', 'examples'):
        own = [p for p in taken if p.is_relative_to(ROOT / name)]
        if own:
            pack(opts.out / f'ai-venture-factory-{name}-v{number}.zip', [(p, str(p.relative_to(ROOT))) for p in (*own, *legal)], date)
    if not opts.no_python:
        python_packages(opts.out, date, taken)
    lines = [f'{sha256(p.read_bytes()).hexdigest()}  {p.name}' for p in sorted(opts.out.iterdir())]
    (opts.out / 'SHA256SUMS').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
