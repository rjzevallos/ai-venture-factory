# Third-party notices

AI Venture Factory is licensed under Apache-2.0 (see [LICENSE](LICENSE)). It keeps the licence of everything that is not its
own. The runtime has no Python dependencies.

## Included in this repository

| Material | Where | Origin | Licence |
| --- | --- | --- | --- |
| Identifiers and rules of a page audit, written again in Python | `src/aifactory/seo_audit.py` | [claude-seo](https://github.com/AgriciDaniel/claude-seo) at `f599db7b1f4dbc3208ae0991792fc4b52181290a` | MIT |
| Server and protocol of Agent Floor, unchanged, only to test the connection with it | `tests/fixtures/floor/upstream/` | [agent-floor](https://github.com/develop212/agent-floor) | MIT, copy next to the files |
| Compact Ponytail skill, adapted as instructions only | `skills/ponytail/` | [Ponytail](https://github.com/dietrichgebert/ponytail/tree/c01848810e995f356b91dfcf5d1d24fa8c5dda67) | MIT, copy next to the files |
| Short quotations of web pages with their addresses, as the evidence of four rehearsed projects | `tests/fixtures/ideas/` | the address in each entry | quotation; the rights stay with their authors |

### claude-seo

MIT License. Copyright (c) 2026 agricidaniel

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated documentation
files (the "Software"), to deal in the Software without restriction, including without limitation the rights to use, copy,
modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit persons to whom the Software
is furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE
WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT
HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

## Optional integrations (upstream code is not bundled)

- [Graphify](https://github.com/Graphify-Labs/graphify/tree/93060102f482ff4c757344187fe51b0192bdc3ad), graphifyy 0.9.133. Copyright 2026 Safi Shamsi and the Graphify contributors. Apache-2.0 with older MIT portions, see the upstream `NOTICE`, `LICENSE`, and `LICENSE-MIT`. Factory ships its own text and local wrapper only.

- [Elephant-Goldfish Model](https://github.com/google/elephant-goldfish-model/tree/b60338cdfbccfd2783ada25473513f3b2a20ac5f), Apache-2.0. Factory adapts the method and ships no upstream code or plugins.

- [Agent Reach](https://github.com/Panniantong/Agent-Reach/tree/af15a76c4a1debb6246e5d99cef1af0535bd56e3), 1.6.3, MIT (copyright 2025 Agent Eyes). Factory ships a public-source evidence import contract, not the upstream runner or browser dependencies.

- [OmniRoute](https://github.com/cheaper-inference/omniroute/tree/5872f8b33e16f835b4b333595404c2b383ae46a9), 3.8.56, MIT, copyright 2026 Cheaper Inference, created by Diego Souza. Factory ships an offline qualification method and script, not upstream gateway code.

## Downloaded from its own source, only when you ask for it

Apart from the Agent Floor test files named above, nothing of this list is in the repository or in the packages.

| Component | When | Source | Licence |
| --- | --- | --- | --- |
| Agent Floor, one reviewed commit, and its build tools | `aifactory setup` | github.com/develop212/agent-floor, registry.npmjs.org | MIT. The interface it builds includes three.js and Phosphor icons (MIT) and the Geist fonts (OFL-1.1). Its build tools: MIT, Apache-2.0, MPL-2.0, ISC, BSD |
| `skills` 1.12.2, with `nostics` 1.4.0, `tar` 8.1.12 and `yaml` 2.9.1, exact versions with integrity | `aifactory setup` | registry.npmjs.org | `skills` and `nostics` MIT; `tar` BlueOak-1.0.0; `yaml` ISC. `skills` also bundles @clack/core, @clack/prompts, simple-git, sisteransi, xdg-basedir (MIT), picocolors and yaml (ISC): see its ThirdPartyNoticeText.txt |
| Godot Engine 4.8 and its export templates | when a project chooses it | github.com/godotengine/godot | MIT |
| OpenSCAD 2021.01 | when a project chooses it | files.openscad.org | GPL-2.0 with CGAL exception; the models you make are yours |
| Blender 5.3.1 | only if you ask for it | download.blender.org | GPL-3.0; the work you make is yours |
| Xvfb and its libraries | with Godot | signed packages of your Ubuntu or Debian mirror | MIT and similar |
| Skills that Human Resources finds | when an employee is trained | their GitHub repositories | each one its own; recorded, and an unclear one waits for you |

Games exported with Godot contain the engine and third-party code. The factory writes their notices next to the program, in
`GODOT-LICENSES.txt`: ship that file with every copy that you distribute.

## Used if you already have them

Claude Code (Anthropic's terms), Node.js (MIT), Bubblewrap (LGPL-2.0-or-later), Git (GPL-2.0), Chromium (BSD-3-Clause), Python
(PSF-2.0), and the model providers that you configure, each one under its own terms.

Unity, Unreal Engine, Visual Studio, Android Studio, FreeCAD, .NET and FFmpeg are only detected. The factory never downloads
them and never accepts a licence for you.

## Not included

No file of BMAD-METHOD, Gentle AI, Engram, Archify, Superpowers, pm-skills, wondelai-skills or Vercel's `skills` is distributed here.
Except for the Ponytail adaptation listed above, the skills in `skills/` were written for this project.

Trademarks belong to their owners. Their names are used only to say what this program works with; none of them endorses it.
