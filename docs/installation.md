# Installation

## What you need

| | Needed for | Version |
| --- | --- | --- |
| Linux, or Windows with WSL2 | the runtime | tested on Ubuntu 26.04 in WSL2 |
| Python | the runtime, without extra packages | 3.11 or later |
| [Claude Code](https://code.claude.com/docs/en/setup) | the Director and, by default, the employees | a recent version, signed in |
| Git | training employees with skills from GitHub | any |
| Node.js | optional: skills search, 3D office, checks of web pages | 22.20 or later |
| Bubblewrap | optional: running and checking what is built | any, with user namespaces allowed |
| Chromium of Playwright | optional: opening web pages, services and drawings to check them | `npx playwright install chromium-headless-shell` |

Godot and OpenSCAD are installed by the factory when a project chooses them.

Without these optional tools you can still research, organise and plan. What needs them says so.

### Systems

| System | Runtime | Skills alone |
| --- | --- | --- |
| Ubuntu in WSL2 | verified | verified |
| Other Linux distributions | should work; not verified yet | yes |
| macOS | not supported: the runtime uses Linux interfaces | yes |
| Windows without WSL | not supported | yes |

## Install with the Claude Code plugin

```text
/plugin install ai-venture-factory --marketplace rjzevallos/ai-venture-factory
```

Versions of Claude Code before 2.1.275 need two steps: `/plugin marketplace add rjzevallos/ai-venture-factory` and
`/plugin install ai-venture-factory@ai-venture-factory`.

The plugin adds one skill to your sessions, about 110 tokens, and no hooks, servers or permissions. The other skills work inside the projects.
When you write an idea it asks before it runs the installer below, creates the project and gives you the line that opens it in another terminal.

To update, run `claude plugin update ai-venture-factory@ai-venture-factory`, open Claude Code again and ask it to update the factory. Removing
the plugin leaves the program, your projects and your settings; `aifactory uninstall` removes the program.

## Install from a terminal

```bash
git clone https://github.com/rjzevallos/ai-venture-factory.git
cd ai-venture-factory
./install.sh
```

The installer copies the program to `~/.local/share/ai-venture-factory`, puts the command `aifactory` in `~/.local/bin` and writes a
commented configuration in `~/.config/ai-venture-factory/config.toml`. It needs no administrator, downloads nothing and does not touch
your Claude Code settings. `./install.sh --help` shows how to choose other folders.

If the command is not found, add the folder to your path:

```bash
export PATH="$HOME/.local/bin:$PATH"
```

Then check the machine and, if you want them, install the optional components:

```bash
aifactory doctor
aifactory setup
```

`aifactory setup` says what it is going to download and asks first; in a script, `aifactory setup --yes` accepts it. It downloads the skills search (npm package `skills`) and [Agent Floor](https://github.com/develop212/agent-floor) from their own
sources, at fixed versions whose content is verified. It takes a minute or two and leaves about 40 MB in the cache of npm.

### Chromium

The checks open web pages with the small Chromium that Playwright installs in `~/.cache/ms-playwright`. The browser of your system is not used:

```bash
npx playwright install chromium-headless-shell
```

### Bubblewrap

```bash
sudo apt install bubblewrap
```

Some distributions forbid user namespaces to ordinary programs. In that case `aifactory doctor` shows `isolation` with the reason
and what was built stays written but not executed. On Ubuntu, `sysctl kernel.apparmor_restrict_unprivileged_userns` with the value 1
means that Bubblewrap needs an AppArmor profile that allows it.

### From a package

The release files also work without Git:

```bash
unzip ai-venture-factory-v0.1.0-alpha.1.zip
cd ai-venture-factory-0.1.0-alpha.1
./install.sh
```

or, as a Python package, `pipx install ./ai_venture_factory-0.1.0a1-py3-none-any.whl`. Check the files first with
`sha256sum -c SHA256SUMS`.

## Only the skills

See [skills.md](skills.md). They work in any agent that reads Agent Skills, without this installer.

## Update

```bash
aifactory update
```

It updates the clone with `git pull --ff-only` and installs it again. With a downloaded release, unpack the new one and run its
`install.sh`. Projects and configuration are kept, and a version that does not start never replaces the one that works.

## Uninstall

```bash
aifactory uninstall
```

It removes the program, the command and the tools it downloaded. Your projects and your configuration stay; the command says where
they are.

## Problems

| Message | What to do |
| --- | --- |
| `there are no projects yet` | `aifactory new "your idea"` |
| `Claude login: not signed in` | start `claude` once and sign in |
| `skills search: aifactory setup` | run it; it needs Node.js 22.20 or later |
| `isolation: ...` | install Bubblewrap, see above |
| A project is `paused` | the reason is written next to it (login, limit reached, server off). Solve it and continue: accepted work is not repeated |
| A task is `blocked` with an unknown result | nobody knows if the model did the work, so it is not sent again by itself. The report gives the command to give it up |
