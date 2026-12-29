#!/usr/bin/env bash
# Installs AI Venture Factory for your user: ./install.sh
#
#   --prefix DIR   where the program goes   (default ~/.local/share/ai-venture-factory)
#   --bin DIR      where the command goes   (default ~/.local/bin)
#   --no-init      do not write ~/.config/ai-venture-factory/config.toml
#
# No sudo, no pip, no network and nothing outside those folders. Repeat it to update; projects and settings are kept.
# It does not change any setting of Claude Code. Remove it with: aifactory uninstall
set -euo pipefail

SOURCE=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)
PREFIX="${XDG_DATA_HOME:-$HOME/.local/share}/ai-venture-factory"
BIN="$HOME/.local/bin"
INIT=1

die() { printf 'install.sh: %s\n' "$*" >&2; exit 1; }

while [ $# -gt 0 ]; do
  case "$1" in
    --prefix) [ $# -ge 2 ] || die "--prefix needs a folder"; PREFIX=$2; shift 2 ;;
    --bin) [ $# -ge 2 ] || die "--bin needs a folder"; BIN=$2; shift 2 ;;
    --no-init) INIT=; shift ;;
    -h|--help) sed -n '2,10s/^# \{0,1\}//p' "${BASH_SOURCE[0]}"; exit 0 ;;
    *) die "unknown option $1 (see --help)" ;;
  esac
done

[ "$(id -u)" -ne 0 ] || die "run it as your normal user, without sudo"
[ "$(uname -s)" = Linux ] || die "the runtime needs Linux; on Windows use WSL2. The skills alone work on any system: npx skills add $SOURCE"
[ -f "$SOURCE/src/aifactory/cli.py" ] || die "run it from a complete copy of the repository"

PYTHON=
for name in python3 python3.14 python3.13 python3.12 python3.11; do
  if command -v "$name" >/dev/null 2>&1 && "$name" -I -c 'import sqlite3, ssl, sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null; then
    PYTHON=$("$name" -I -c 'import os, sys; print(os.path.realpath(sys.executable))')
    break
  fi
done
[ -n "$PYTHON" ] || die "Python 3.11 or later is needed (with its ssl and sqlite3 modules)"

mkdir -p -- "$PREFIX" "$BIN"
PREFIX=$(cd "$PREFIX" && pwd -P)
BIN=$(cd "$BIN" && pwd -P)
case "$PREFIX/" in "$SOURCE"/*) die "choose a --prefix outside the repository" ;; esac
APP="$PREFIX/app"
if [ -e "$APP" ] && [ ! -f "$APP/installed.json" ]; then die "$APP exists and was not made by this installer"; fi
if [ -e "$BIN/aifactory" ] && ! grep -q 'aifactory.cli' "$BIN/aifactory" 2>/dev/null; then die "$BIN/aifactory exists and is another program"; fi

# The new version is complete before it takes the place of the previous one.
NEW=$(mktemp -d "$PREFIX/.new.XXXXXX")
trap 'rm -rf -- "$NEW"' EXIT
mkdir -- "$NEW/aifactory"
(cd "$SOURCE/src/aifactory" && tar --exclude=__pycache__ --exclude=_data -cf - .) | tar -xf - -C "$NEW/aifactory" --no-same-owner
mkdir -- "$NEW/aifactory/_data"
(cd "$SOURCE" && tar --exclude=__pycache__ --exclude=node_modules --exclude=component.json --exclude=local.toml -cf - \
  config session-commands tools skills scripts/install_components.sh LICENSE NOTICE THIRD_PARTY_NOTICES.md) | tar -xf - -C "$NEW/aifactory/_data" --no-same-owner
"$PYTHON" -I -c 'import json, sys; json.dump({"source": sys.argv[1], "prefix": sys.argv[2], "bin": sys.argv[3]}, open(sys.argv[4], "w"))' \
  "$SOURCE" "$PREFIX" "$BIN" "$NEW/installed.json"
"$PYTHON" -I -S -B -c 'import sys; sys.path.insert(0, sys.argv[1]); import aifactory.cli' "$NEW" || die "this copy does not start; nothing was changed"
chmod 755 -- "$NEW"
if [ -e "$APP" ]; then mv -- "$APP" "$NEW.old"; fi
mv -- "$NEW" "$APP"
rm -rf -- "$NEW.old"

"$PYTHON" -I - "$PYTHON" "$APP" "$BIN/aifactory" <<'PY'
import os, shlex, sys
python, app, target = sys.argv[1:]
code = f'import sys; sys.path.insert(0, {app!r}); from aifactory.cli import main; sys.exit(main())'
with open(target + '.new', 'w') as out:
    out.write(f'#!/bin/sh\nexec {shlex.quote(python)} -I -S -B -c {shlex.quote(code)} "$@"\n')
os.chmod(target + '.new', 0o755)
os.replace(target + '.new', target)
PY

echo "Installed $("$BIN/aifactory" --version) in $APP"
[ -z "$INIT" ] || "$BIN/aifactory" init
case ":$PATH:" in *":$BIN:"*) ;; *) echo "Add $BIN to your PATH to use the command: export PATH=\"$BIN:\$PATH\"" ;; esac
