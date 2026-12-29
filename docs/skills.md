# The skills

Skills in the [Agent Skills](https://agentskills.io/specification) format. They work in Claude Code and other agents that read
the format, without installing the runtime.

| Skill | Ask for it when you want to |
| --- | --- |
| `ai-venture-factory` | turn an idea into a first version; it coordinates the others |
| `factory-startup` | research a market and decide if an idea is worth testing |
| `factory-product-manager` | decide the smallest version and write requirements that can be tested |
| `factory-technology` | choose engine, language and tools with evidence |
| `factory-hr` | hire, train, try out and replace AI specialists |
| `factory-skill-discovery` | find, compare, review and install a skill |
| `factory-software` | design, build and test a digital product |
| `factory-marketing` | position it, prepare the launch, brand and search |
| `factory-quality` | judge the work of somebody else |
| `factory-reporting` | write a report with evidence in one page |
| `factory-project-memory` | continue tomorrow without explaining everything again |
| `factory-model-router` | give each kind of work the right model |
| `factory-agent-floor` | see who is working on what |
| `ponytail` | keep coding work as small as the task allows |
| `graphify` | navigate code with an optional, local project graph |
| `elephant-goldfish` | prepare a fresh, bounded review in the existing Quality department |
| `agent-reach` | import optional, approved public research evidence without browser access |
| `omniroute` | qualify an optional gateway offline without activating it |

Three pairs of the first design became one skill each, because they repeated the same instructions: the director is part of
`ai-venture-factory`, the recruiter of `factory-hr`, and market research of `factory-startup`.

## Install them

The [plugin](installation.md#install-with-the-claude-code-plugin) brings the first one and offers the runtime. To have the skills without it:

With the [skills](https://github.com/vercel-labs/skills) program, which needs Node.js:

```bash
npx skills add rjzevallos/ai-venture-factory --list
npx skills add rjzevallos/ai-venture-factory --skill ai-venture-factory
npx skills add rjzevallos/ai-venture-factory --skill factory-hr
npx skills add rjzevallos/ai-venture-factory --skill '*' -a claude-code
```

From a clone, write its folder instead of `rjzevallos/ai-venture-factory`. Without Node.js, copy the folders you want into
`.claude/skills/` of a project or into `~/.claude/skills/`.

Then write your request in Claude Code, or `/ai-venture-factory I want to create...`.

## Optional integrations

See [activation states and evaluation](optional-capabilities-evaluation.md) before enabling any optional tool.

## What a skill gives you and what it does not

A skill is a method that your agent follows. It does not include the program.

| | Only the skills | With the runtime |
| --- | --- | --- |
| Method, questions, formats, criteria, examples | yes | yes |
| Separate employees with their own records | no: your agent plays the roles | yes |
| Generated code runs isolated | no: with your permissions, if you run it | yes |
| Work that is not repeated after an interruption | no | yes |
| Ranking of skills by stars, commit, licence and security review | guided, with a small script | automatic |
| Limits of consumption, several providers | advice | yes |
| 3D office | no | yes |

## One text, two uses

The employees of the runtime learn from the same files: for example, the Market Analyst reads
`skills/factory-startup/references/market-research.md`. When you improve a reference, both improve.
