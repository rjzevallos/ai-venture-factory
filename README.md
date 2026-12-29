<p align="center"><img src="assets/banner.svg" alt="AI Venture Factory: write an idea, hire the company that builds it" width="100%"></p>

<p align="center"><b>English</b> · <a href="README.es.md">Español</a> · <a href="docs/installation.md">Installation</a> · <a href="docs/user-guide.md">User guide</a> · <a href="docs/results.md">Real results</a></p>

AI Venture Factory turns one sentence into a small virtual company. It researches the idea, chooses the technology, hires the
specialists that product needs, builds a first version and has it judged by an employee who did not make it.

> **Alpha, for testing.** The whole path works with real models, but the evaluator does not accept every product: some keep a low score after
> several corrections. It uses the tokens of your own account. Read [what was measured](docs/results.md) before you rely on it.

It runs on your machine, on top of [Claude Code](https://code.claude.com/docs/en/overview), and it is written in Python without dependencies.

## Quick start

You need Linux or Windows with WSL2, Python 3.11 or later, Git and [Claude Code](https://code.claude.com/docs/en/setup) signed in. To run and check
what is built you also need Bubblewrap, and Node.js 22.20 or later with the Chromium of Playwright for web pages; `aifactory doctor` says what is missing.

In Claude Code, install the plugin and write your idea:

```text
/plugin install ai-venture-factory --marketplace rjzevallos/ai-venture-factory
```

```text
/ai-venture-factory:ai-venture-factory I want to create...
```

The first time it asks before it installs the program. Then it creates the project of your idea and gives you one line to paste in another terminal.

Run the `aifactory resume` line it gives you. If you installed the optional 3D office, open the URL printed in that terminal.

## What it looks like

<p align="center"><img src="assets/office.jpg" alt="The 3D office of a real project: rooms for Direction, Startup, Software, Marketing, Human Resources, Workshop Operations and Compliance, with one person for each employee" width="100%"></p>

<p align="center"><sub>The office of the workshop agenda below when its team finished. Each person is an employee, and their state comes from recorded events.
Drawn by <a href="https://github.com/develop212/agent-floor">Agent Floor</a>.</sub></p>

These examples came from one-sentence synthetic briefs in Spanish. One example guide was redacted for distribution.

| | |
| --- | --- |
| ![A ship shoots down a drone between a planet of iron and a beacon](examples/space-game/pictures/combat.png) | ![The agenda of a repair workshop, which refuses an overlapping appointment and explains why](examples/workshop-saas/pictures/overlap.png) |
| **"An original 2D space exploration game for PC"** A Godot 4 project for Windows and Linux, played with keyboard and gamepad. [Accepted after three corrections](examples/space-game/) | **"A B2B SaaS to automate the appointments of car repair workshops"** A service with stored data and its page. [Accepted after one correction, 24 of 24 steps](examples/workshop-saas/) |
| ![The shop of a brand of modular desk organisers](examples/desk-organisers/pictures/shop.png) | ![The ground floor of the house, with its dimensions and furniture](examples/compact-house/pictures/ground-floor.png) |
| **"A brand of modular desk organisers, sold online"** Four measured models with the key that joins them, a brand, its costs and a shop. [Accepted after two corrections](examples/desk-organisers/) | **"A modern house of 120 square metres on two floors"** Two parametric models, both floor plans, a section and a report. [Accepted after one correction](examples/compact-house/) |
| ![The board of a cooperative game about a coral reef](examples/reef-board-game/pictures/board.png) | ![A page that recognises an invented word said by a synthetic voice](examples/speech-lab/pictures/recognised.png) |
| **"A cooperative board game about saving a coral reef, for families"** Sheets to print, rules and a simulator that checks the balance. [Not accepted yet: two documents disagree on one point](examples/reef-board-game/) | **"A speech recognition platform for low-resource languages"** A recogniser with its tests, a service and its page. [Accepted after one correction; a second version was not](docs/results.md) |

[All the examples](examples/), with their files, scores and defects. [What was measured and what was not](docs/results.md)

### Choose how to use it

| Mode | What you get |
| --- | --- |
| **Claude Code plugin** | Start with one idea; the plugin asks before installing the runtime. |
| **Terminal** | Run `aifactory` directly, including project state and the optional 3D office. |
| **Agent Skills** | Use the 18 skills without installing the runtime or getting a 3D office. |

Without the plugin, from a terminal:

```bash
git clone https://github.com/rjzevallos/ai-venture-factory.git
cd ai-venture-factory
./install.sh
```

```bash
aifactory doctor     # what this machine has and what is missing
aifactory setup      # skills search and 3D office; without them the rest works
aifactory new "your idea, in your own words and language"
```

The first answer says that your team is already working on the idea and gives an address: copy it into your browser and watch that company work in 3D.
Every project has its own, so four open projects are four companies.

The Director stops when the plan is ready. Read its `report.html`, approve that exact content in your own terminal and build it:

```bash
aifactory approve <project> <venture> --phrase "..."   # the report shows the whole phrase
aifactory build <project> <venture>
```

[The user guide](docs/user-guide.md) goes on from there. The installer needs no administrator, downloads nothing and does not change your Claude Code settings.
[Installation in detail](docs/installation.md), with other systems, packages, updates and removal.

### Only the skills

If you do not want the runtime, eighteen [Agent Skills](https://agentskills.io) carry the method to Claude Code and other agents. `npx` comes with Node.js:

```bash
npx skills add rjzevallos/ai-venture-factory --list
npx skills add rjzevallos/ai-venture-factory --skill '*' -a claude-code
```

Then write your idea, or `/ai-venture-factory I want to create...`. A skill is a method that your agent follows. It does not bring separate
employees, isolation, checkpoints, limits or the 3D office: [what each mode gives you](docs/skills.md#what-a-skill-gives-you-and-what-it-does-not).

## The problem

Ask an AI agent for a product and you usually get a web page, whatever you asked for. The same model writes it, says that it works and
gives itself a good mark. When the session ends, nobody remembers why anything was decided.

A company does it differently: somebody finds out what customers need, somebody else chooses the tools, people are hired for what is
missing, and the person who approves the work is not the one who made it. This project gives an agent that structure and lets a program,
not the model, keep the records and check the results.

## How it works

```mermaid
flowchart LR
  idea([Your idea]) --> research[Research] --> tech[Technology] --> org[Organisation] --> train[Training] --> drafts[Drafts]
  drafts --> you{You approve}
  you --> build[Build] --> run[Run in isolation] --> judge[Independent evaluation]
  judge -->|limited corrections| build
  judge --> result[/Product, evidence<br>and verdicts/]
```

- The **Director** is a Claude Code session. It researches, decides and talks to you.
- The **employees** receive a bounded text and return a text. They have no tools and cannot touch your files.
- **Python** plans, checks, stores and runs. A model cannot declare its own work verified.
- **You** approve the exact content that will be built, in your own terminal.

[Architecture](docs/architecture.md)

## A company for each idea

There is no fixed list of departments. This is the team that made the workshop agenda. Six people of the permanent staff fitted; nobody knew how the
appointments of a lift are planned, nor the rules for the data of customers, so two people were hired.

```mermaid
flowchart TB
  D[Factory Director]
  D --> S[Startup] & W[Software] & M[Marketing] & O[Workshop operations<br><i>new department</i>] & C[Compliance and privacy<br><i>new department</i>] & H[Human Resources]
  S --> s1[Competitive analyst] & s2[Business analyst]
  W --> w1[Solution architect] & w2[Backend developer] & w3[Frontend developer]
  M --> m1[Launch manager]
  O --> o1[Workshop planner<br><i>hired for this</i>]
  C --> c1[Data protection specialist<br><i>hired for this</i>]
  H --> h1[Talent evaluator<br><i>judges, never writes</i>]
```

## Hiring somebody

> HR, hire a senior Unity and C# specialist with experience in AI for NPCs and graphics optimisation.

Human Resources wrote the profile, read the published skills in the order of their GitHub stars, kept the first one that really taught each competency and
asked for a sample that somebody else judged:

| Competency | Chosen skill | Stars | More stars, but no |
| --- | --- | --- | --- |
| Architecture in C# | scenario-unity-architecture | 5,995 | unity-csharp-scripting (17,568): a general guide |
| Navigation | unity-navmesh | 17,568 | game-ai (54,573): ambiguous, several with that name |
| Decisions and perception | unity-state-machines | 41 | game-developer (12,773): too general |
| Graphics | scenario-unity-rendering-lighting | 5,995 | game-developer (12,773): too general |

Unity was not installed, so the answer was: *hired and passed the written test, but the code has not been compiled or run*.
[The whole record](examples/hiring/), also with an external skill that was added, tried and taken away.

## What you can ask for

| Idea | What the first version is made of |
| --- | --- |
| A video game | a Godot project, played with keyboard and gamepad, and exported to Windows and Linux once the export templates are installed |
| A SaaS or another service with saved data | a server with SQLite, tested with two customers and a restart, and its web page |
| A web page, a shop or an interactive tool | an HTML application used in Chromium on a desktop and a phone screen |
| A product to manufacture | an OpenSCAD model whose real dimensions are measured, and its STL |
| Something to print, such as a board game | vector sheets at their real size, its texts and, if it has numbers, a simulator with tests |
| A conceptual building | a parametric model, plans in SVG or DXF, and its report |
| A data or AI system | modules with tests and measured results, documents and data |
| Another language or engine, such as Unity | source code that is reviewed but **not** compiled here, and the report says so |

You can also use it only to research an idea, to hire and test specialists or to choose a technology.

## Models

By default everything works with Claude Opus 5.6 through your own Claude Code. Every role can use another model:

```toml
# ~/.config/ai-venture-factory/config.toml
profile = "mixed"

[profiles.mixed]
director = "claude-cli:claude-opus-5-6"
worker = "openai:gpt-6.2-sol"
coder = "lmstudio:qwen4-coder"
evaluator = "claude-cli:claude-opus-5-6"

[providers.lmstudio]
type = "openai-compatible"
base_url = "http://127.0.0.1:1234/v1"

[limits]
tokens_per_project = 2000000
concurrency = 2
```

Supported types: Claude Code, Anthropic API, OpenAI API, servers compatible with OpenAI (LM Studio, vLLM, LiteLLM, llama.cpp), Ollama and Strata.
In this version only Claude Code was tested with real work; the others were tested against a local server that imitates them.
Claude Code remains the default Director. The opt-in native Codex Director uses Strata Swift for employee work; live acceptance is separate from the local setup checks. [Providers, roles, limits and fallback](docs/providers.md)

## Make it yours

- **A new employee or department**: ask for it. "HR, hire a perfumer who knows EU cosmetics rules." It belongs to that project.
- **For all new projects**: edit `config/company.json`. [How](docs/extending.md#a-department-or-an-employee)
- **An external skill**: "Add this skill to the designer: https://github.com/...". It is read, reviewed, fixed at one commit and given only to
  that person. You can go back to the previous version, or take it away.
- **A provider, a tool or a kind of file**: [docs/extending.md](docs/extending.md)

## How work is judged

1. Before anything is built, a reviewer who does not plan writes the obligatory requirements from your sentence, from your own criteria
   if you give them (`aifactory new "idea" --criteria FILE`) and from what the craft takes for granted. The plan has to say who meets each one.
2. The real tool opens the result inside the isolation, plays the steps, measures and takes pictures.
3. A quality department judges it without the author's explanations; only the reviewers that the product needs take part. Every
   obligatory requirement needs a proof that Python checks: a passed step or test, a verbatim quote, a picture that was shown or a
   measured number. A file that only contains the code proves nothing, and a check that did not run is "verification pending".
4. Nine dimensions are scored from 1 to 5, each with its own rubric: function, visual quality, experience, originality, performance,
   maintainability, fit of the technology, coherence and quality of what is delivered. Below 3 in any of them it is rejected; the
   target is 4 in each one that applies, and nothing is averaged. The department accepts it with every requirement met and every
   dimension at 4; with every requirement met and nothing below 3 it is a prototype ready for your decision.
5. What is not accepted is improved up to three times, only in the files that failed: first what is obligatory, then the
   dimensions below the target. When a correction does not help, the next one is a different one. The best verified version is
   the one delivered, and `aifactory revert <project> <slug>` goes back to any of them.
6. The department gives its opinion and you decide. After every judged build you have the same three options: keep it as it is
   (`aifactory accept <project> <slug>`), improve it once more (`aifactory improve <project> <slug>`, as many times as you want, now or later) or stop. Your decision
   never rewrites the department's verdict: the report and `aifactory quality` show both.

"Accepted" is about that file, identified by its SHA-256. It does not replace a professional where one is needed.
[Human Resources and quality](docs/human-resources.md)

## Security and privacy

- Generated code runs only inside Bubblewrap: without network, your files or your environment.
- `autonomy = "ask"` is the default: Claude Code asks before it acts. The autonomous mode is your own choice, and it is honest to say what it
  means: the Director then works with your user permissions and no questions.
- Publishing, deploying, buying and approving stay with you in both modes.
- Keys come from environment variables and are never written. There is no telemetry.
- Your ideas go to the model providers that you configure, under their terms, and to the web searches of the Director.

[SECURITY.md](SECURITY.md) also says what is **not** protected.

## Known limits

- Linux and WSL2 only. The skills work anywhere.
- It makes small first versions, not finished commercial products. Every file has a limited size.
- An evaluator is a model too: stricter than the author, not infallible.
- The frame rate of a game is measured while the processor draws it. It says little about your graphics card.
- Unity, Unreal, Blender and FreeCAD are detected but the factory does not build with them yet.
- A complete project uses many generations. Set `[limits]` and look at the consumption in the report.
- Nothing here is a certified document of architecture, medicine, law or engineering.

## Contributing

[CONTRIBUTING.md](CONTRIBUTING.md) explains how to prepare, test and propose a change. The tests need no account and no key.
See also the [roadmap](ROADMAP.md), the [code of conduct](CODE_OF_CONDUCT.md) and [how to report a vulnerability](SECURITY.md#report-a-vulnerability).

## Licence and credits

[Apache-2.0](LICENSE). Copyright 2026 [rjzevallos](https://github.com/rjzevallos).

### Acknowledgments

Thanks to the maintainers and contributors of these projects:

- [Ponytail](https://github.com/dietrichgebert/ponytail): Adapted as an instruction-only skill; the upstream installer and hooks are not included.
- [Elephant-Goldfish Model](https://github.com/google/elephant-goldfish-model): The memory method is adapted; the upstream plugin and code are not bundled.
- [Graphify](https://github.com/Graphify-Labs/graphify): Optional local code indexing; we ship our own wrapper, not the upstream engine.
- [Agent Reach](https://github.com/Panniantong/Agent-Reach): Optional public-source research; we ship an evidence import format, not the upstream runner.
- [OmniRoute](https://github.com/cheaper-inference/omniroute): Optional model routing; we ship offline compatibility checks, not the gateway.
- [Agent Floor](https://github.com/develop212/agent-floor): Powers the optional 3D office; a test fixture is included.
- [skills](https://github.com/vercel-labs/skills): Powers optional skill discovery and is downloaded separately.
- [claude-seo](https://github.com/AgriciDaniel/claude-seo): Some SEO audit rules were adapted and rewritten in Python.

See [Third-party notices](THIRD_PARTY_NOTICES.md) for licenses, pinned revisions and which components are downloaded.

This is an independent project. It is not affiliated with Anthropic or with any other company named here.
