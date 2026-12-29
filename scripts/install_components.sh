#!/usr/bin/env bash
# Installs the two reviewed third-party components of the virtual company, inside this repository only:
#   tools/skills-bridge/node_modules  the `skills` package 1.12.2 (skills.sh search and staging)
#   vendor/agent-floor                the Agent Floor server and its built web UI, at one pinned commit
# Run by the owner (aifactory setup). Needs network access to github.com and registry.npmjs.org.
# Nothing is installed globally, no npm lifecycle script runs, Electron is never downloaded, and it is safe to repeat.
set -euo pipefail

REPO=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd -P)
SOURCE="$REPO/tools/skills-bridge"
BRIDGE="${AIFACTORY_BRIDGE:-$SOURCE}"
FLOOR="${AIFACTORY_OFFICE:-$REPO/vendor/agent-floor}"
VENDOR=$(dirname "$FLOOR")

SKILLS_VERSION=1.12.2
FLOOR_URL=https://github.com/develop212/agent-floor.git
FLOOR_COMMIT=c5422bbea7d6d7c814dd8ef60737ccaebef8e6e8
FLOOR_TREE=92a6967cbdbdd6f22214c23ed31247111628486c
FLOOR_PATHS=(server shared LICENSE package.json)
NPM_FLAGS=(--ignore-scripts --no-audit --no-fund --registry=https://registry.npmjs.org/)

export npm_config_ignore_scripts=true npm_config_update_notifier=false ELECTRON_SKIP_BINARY_DOWNLOAD=1 GIT_TERMINAL_PROMPT=0

WORK=
cleanup() { [ -z "$WORK" ] || rm -rf -- "$WORK"; }
trap cleanup EXIT

say() { printf '%s\n' "$*"; }
die() { printf 'install_components: %s\n' "$*" >&2; exit 1; }
digest() { sha256sum -- "$1" | cut -d' ' -f1; }
PYTHON="${AIFACTORY_PYTHON:-/usr/bin/python3}"
py() { "$PYTHON" -I -S -B "$@"; }

[ $# -eq 0 ] || die "this command takes no arguments"
[ "$(id -u)" -ne 0 ] || die "run it as your normal user, not as root"
[ -z "${FACTORY_SESSION:-}" ] || die "founder only: run it outside a project session"
for tool in git sha256sum tar "$PYTHON"; do
  command -v "$tool" >/dev/null 2>&1 || die "$tool is missing: install it and run this again"
done
for tool in node npm; do
  command -v "$tool" >/dev/null 2>&1 || die "$tool is missing: install Node.js 22.20 or later (https://nodejs.org) and run this again"
done
NODE=$(node -p process.execPath) || die "node does not run"
version=$(node -p process.versions.node)
IFS=. read -r major minor _ <<<"$version"
if [[ ! "$major" =~ ^[0-9]+$ || ! "$minor" =~ ^[0-9]+$ ]] || ((major < 22 || (major == 22 && minor < 20))); then
  die "Node >= 22.20 is required, found ${version:-none}"
fi
[ -x "$NODE" ] || die "cannot find the Node executable"

# ---------------------------------------------------------------- skills bridge

# The lockfile must pin exactly the reviewed version, from the public registry, with integrity for every package.
check_lock() {
  py - "$1" "$SKILLS_VERSION" <<'PY' || die "the bridge lockfile is not acceptable"
import json, sys
lock = json.load(open(sys.argv[1]))
packages = {k: v for k, v in lock.get('packages', {}).items() if k}
problems = [k for k, v in packages.items() if not str(v.get('integrity', '')).startswith('sha512-')
            or not str(v.get('resolved', '')).startswith('https://registry.npmjs.org/')]
if packages.get('node_modules/skills', {}).get('version') != sys.argv[2]:
    problems.append('skills is not ' + sys.argv[2])
if problems:
    sys.exit('lockfile problem: ' + '; '.join(problems[:5]))
PY
}

install_bridge() {
  say "licences: skills, nostics (MIT), tar (BlueOak-1.0.0), yaml (ISC); see THIRD_PARTY_NOTICES.md"
  local lock="$BRIDGE/package-lock.json" record="$BRIDGE/package-lock.sha256" recorded installed
  if [ "$BRIDGE" != "$SOURCE" ]; then
    mkdir -p -- "$BRIDGE"
    cp -- "$SOURCE/bridge.mjs" "$SOURCE/package.json" "$SOURCE/package-lock.json" "$SOURCE/package-lock.sha256" "$BRIDGE/"
  fi
  if [ ! -f "$BRIDGE/bridge.mjs" ] || [ ! -f "$BRIDGE/package.json" ]; then die "tools/skills-bridge is incomplete"; fi
  if [ ! -f "$lock" ]; then
    say "skills bridge: creating the lockfile for skills $SKILLS_VERSION (first run)"
    WORK=$(mktemp -d "$BRIDGE/.lock.XXXXXX")
    cp -- "$BRIDGE/package.json" "$WORK/"
    (cd "$WORK" && npm install --package-lock-only "${NPM_FLAGS[@]}" >&2) || die "npm could not create the lockfile"
    [ -f "$WORK/package-lock.json" ] || die "npm created no lockfile"
    check_lock "$WORK/package-lock.json"
    if [ -f "$record" ]; then
      [ "$(digest "$WORK/package-lock.json")" = "$(cat "$record")" ] ||
        die "package-lock.json is missing and a new one differs from package-lock.sha256; restore the original"
    else
      digest "$WORK/package-lock.json" >"$WORK/record"
      mv -- "$WORK/record" "$record"
    fi
    mv -- "$WORK/package-lock.json" "$lock"
    cleanup; WORK=
  fi
  [ -f "$record" ] || die "package-lock.sha256 is missing; restore it (or remove package-lock.json to start again)"
  recorded=$(cat "$record")
  [ "$(digest "$lock")" = "$recorded" ] || die "package-lock.json is not the recorded one; restore it"
  check_lock "$lock"

  installed=$(py -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' \
    "$BRIDGE/node_modules/skills/package.json" 2>/dev/null || true)
  if [ "$installed" = "$SKILLS_VERSION" ] && [ "$(component_field lock_sha256)" = "$recorded" ]; then
    say "skills bridge: already installed"
  else
    say "skills bridge: installing skills $SKILLS_VERSION"
    rm -f -- "$BRIDGE/component.json"
    (cd "$BRIDGE" && npm ci "${NPM_FLAGS[@]}" >&2) || die "npm ci failed for the skills bridge"
    [ "$(digest "$lock")" = "$recorded" ] || die "npm changed package-lock.json; nothing is enabled"
    installed=$(py -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' "$BRIDGE/node_modules/skills/package.json") ||
      die "the skills package was not installed"
    [ "$installed" = "$SKILLS_VERSION" ] || die "skills $installed was installed instead of $SKILLS_VERSION"
  fi
  # Written last: without it skill_acquisition refuses to use the bridge.
  py - "$BRIDGE/component.json" "$SKILLS_VERSION" "$recorded" "$NODE" "$(digest "$BRIDGE/bridge.mjs")" <<'PY'
import json, os, sys
path, version, lock, node, bridge = sys.argv[1:]
with open(path + '.new', 'w') as handle:
    json.dump({'name': 'skills', 'version': version, 'lock_sha256': lock, 'node': node, 'bridge_sha256': bridge}, handle, indent=2)
    handle.write('\n')
os.replace(path + '.new', path)
PY
}

component_field() {
  py -c 'import json,sys; print(json.load(open(sys.argv[1])).get(sys.argv[2], ""))' "$BRIDGE/component.json" "$1" 2>/dev/null || true
}

# ---------------------------------------------------------------- Agent Floor

# manifest write|check DIR: digests of every file of the component; check refuses extra, missing or changed files.
manifest() {
  py - "$1" "$2" "$FLOOR_URL" "$FLOOR_COMMIT" "$FLOOR_TREE" <<'PY'
import hashlib, json, os, sys
mode, root, url, commit, tree = sys.argv[1:]
target = os.path.join(root, 'component.json')
files = {}
for folder, names, leaves in os.walk(root):
    for name in names + leaves:
        path = os.path.join(folder, name)
        if os.path.islink(path):
            sys.exit('symbolic link in the component')
        if os.path.isfile(path) and path != target:
            files[os.path.relpath(path, root)] = hashlib.sha256(open(path, 'rb').read()).hexdigest()
wanted = {'name': 'agent-floor', 'repository': url, 'commit': commit, 'tree': tree, 'license': 'MIT',
          'files': dict(sorted(files.items()))}
for name in ('server/index.mjs', 'shared/protocol.js', 'dist/index.html', 'LICENSE', 'package.json'):
    if name not in files:
        sys.exit('missing ' + name)
if mode == 'write':
    with open(target, 'w') as handle:
        json.dump(wanted, handle, indent=2)
        handle.write('\n')
elif json.load(open(target)) != wanted:
    sys.exit('files differ from the manifest')
PY
}

install_floor() {
  if [ -e "$FLOOR" ] || [ -L "$FLOOR" ]; then
    if [ ! -L "$FLOOR" ] && manifest check "$FLOOR" 2>/dev/null; then
      say "agent-floor: already installed at $FLOOR_COMMIT"
      return
    fi
    say "agent-floor: the installed copy is not the recorded one; building it again"
  fi
  mkdir -p -- "$VENDOR"
  [ ! -L "$VENDOR" ] || die "vendor must be a real folder"
  WORK=$(mktemp -d "$VENDOR/.build.XXXXXX")
  local source="$WORK/source" out="$WORK/out" got
  local -a git=(git -C "$source" -c core.hooksPath=/dev/null -c core.autocrlf=false -c core.symlinks=false -c protocol.allow=never
    -c protocol.https.allow=always)

  say "agent-floor: fetching $FLOOR_COMMIT (MIT licence, by its own authors)"
  mkdir -- "$source" "$out" "$WORK/home"
  "${git[@]}" init --quiet
  "${git[@]}" fetch --quiet --depth 1 --no-tags "$FLOOR_URL" "$FLOOR_COMMIT" || die "could not fetch agent-floor"
  got=$("${git[@]}" rev-parse --verify 'FETCH_HEAD^{commit}') || die "the fetched object is not a commit"
  [ "$got" = "$FLOOR_COMMIT" ] || die "fetched commit $got instead of $FLOOR_COMMIT"
  got=$("${git[@]}" rev-parse --verify 'FETCH_HEAD^{tree}') || die "the fetched commit has no tree"
  [ "$got" = "$FLOOR_TREE" ] || die "fetched tree $got instead of $FLOOR_TREE"
  "${git[@]}" checkout --quiet --detach "$FLOOR_COMMIT" || die "could not check out agent-floor"
  # The server files come from the verified commit, not from the folder where build tools run.
  "${git[@]}" archive --format=tar --output="$WORK/pristine.tar" "$FLOOR_COMMIT" "${FLOOR_PATHS[@]}" || die "could not export the server"
  tar -xf "$WORK/pristine.tar" -C "$out" --no-same-owner

  say "agent-floor: installing its build tools (no lifecycle scripts)"
  # Vite needs its optional native binding, so optional packages stay; Electron's binary only comes from its install script.
  (cd "$source" && npm ci "${NPM_FLAGS[@]}" >&2) || die "npm ci failed for agent-floor"
  "${git[@]}" diff --quiet HEAD -- package.json package-lock.json || die "npm changed the pinned agent-floor lockfile"
  [ ! -e "$source/node_modules/electron/dist" ] || die "an Electron binary was downloaded; refusing"
  rm -rf -- "$source/node_modules/electron"

  say "agent-floor: building the web interface"
  (cd "$source" && env -i HOME="$WORK/home" PATH="$(dirname -- "$NODE"):/usr/bin:/bin" LANG=C \
    "$NODE" node_modules/vite/bin/vite.js build >&2) || die "the web interface did not build"
  [ -f "$source/dist/index.html" ] || die "the build produced no dist/index.html"
  cp -R -- "$source/dist" "$out/dist"
  manifest write "$out" || die "the built component is incomplete"

  if [ -e "$FLOOR" ] || [ -L "$FLOOR" ]; then mv -- "$FLOOR" "$WORK/previous"; fi
  mv -- "$out" "$FLOOR"
  manifest check "$FLOOR" || die "the installed component does not match its manifest"
  cleanup; WORK=
  say "agent-floor: installed at $FLOOR_COMMIT"
}

install_bridge
install_floor
say "Components ready."
