# Installation by platform

Use the existing Python runtime on Linux or WSL2. Standalone skill text and the offline diagnostic can be checked on native Windows and macOS, but the runtime has not been qualified on those platforms. A successful package install is not a successful runtime or isolation check.

## Linux and Windows through WSL2

From the complete public source or release archive, in a normal user shell:

```bash
./install.sh
```

Run `aifactory doctor --offline --json` to check the platform and the Bubblewrap boundary without starting a model or checking account credentials. To create a project without starting a provider, use `aifactory new "A fictional notebook index" --no-start`. The installed `aifactory update` and `aifactory uninstall` commands manage the local installation and preserve project state according to the existing installer contract. Use a Linux filesystem for the WSL2 Factory workspace; Windows-mounted paths are not acceptance evidence for private Linux ownership, locks, or atomic replacement.

## Native Windows and macOS (Intel and Apple Silicon)

The native supported path for now is **standalone skills**, not provider-backed execution or an unisolated Factory port. The instructions are in [the skills guide](skills.md). For a local readiness diagnosis from a complete public source tree, run this from PowerShell or a macOS shell with Python 3.11 or later:

```text
python -c "import sys; sys.path.insert(0, 'src'); from aifactory.cli import main; raise SystemExit(main(['doctor', '--offline', '--json']))"
```

On these systems, exit code 1 and `core.state: unsupported` are expected. Do not work around the gate. On native Windows, WSL2 is the current operational route; a dedicated Linux VM through Hyper-V is an alternative to qualify where WSL2 is unsuitable. On macOS, select a dedicated Linux guest under the local virtualization platform, matching the machine's architecture. A VM only becomes an accepted isolation backend after testing its actual boundary and the Linux guest runtime. Neither virtualization candidate was run in this audit.

A candidate guest must deny all unrelated mounts, ambient credentials, host loopback, and egress by default; exercise process isolation, write confinement, negative access controls, restart, and approved MCP transport on each host. Do not use shared host folders, disable mandatory host controls, or substitute job management or a process timeout for an isolation boundary. The runtime keeps generated execution blocked if no verified backend exists.

## What the checks prove

| Area | Core or optional | Status and current limits |
| --- | --- | --- |
| Paths, permissions and locking | Core | `pathlib` helps with path syntax, but checkpoints use Linux/POSIX owner checks, `fcntl` locks, descriptor-relative operations and no-follow opens; Windows ACLs and reparse points are not interchangeable. macOS POSIX APIs do not supply Linux namespaces. |
| Python packaging | Core Python; packaging optional | Linux installer uses a Python with SSL/SQLite and system shell/archive tools. Package construction and discovery can be tested independently of starting the runtime. No native Windows or macOS update/uninstall procedure is certified. |
| MCP and profiles | Local MCP core; hosted inference optional | Clean WSL2 installation has offline Python stdio MCP and profile tests. Desktop client discovery, native process interaction, and account authentication require separate evidence on each host. |
| Agent Floor and tooling | Optional | Node, browser/device/game tooling and the Office UI have separate dependencies and are not installed as part of the core smoke test. No cross-platform live Office claim. |
| GPU, Strata, Swift and gateways | Optional | Core project creation, local persistence, catalog, HR/MCP and Quality can be exercised without any of them. The opt-in Codex profile's live Swift requirement is recorded in the [native host matrix](native-host-compatibility.md). No fallback is inferred. |
| Sandbox | Required for generated execution | Current backend: Linux Bubblewrap with a positive capability probe. Native Windows and macOS report `blocked`; VM routes above are candidates, not an automatic fallback. |

## CI evidence

The public CI template separates Ubuntu installation, runtime/checkpoint/MCP and isolation tests from the portable package, schema, catalog and doctor jobs on Ubuntu, Windows, macOS Intel and macOS Apple Silicon. A failed namespace probe fails the isolation job without relaxing AppArmor. A successful portable job is not native runtime acceptance. The matrix was prepared locally; GitHub jobs have not been run as part of this audit.
