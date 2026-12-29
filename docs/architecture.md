# Architecture

One idea is one project; one project has one Director; employees write, programs check, and you decide.

## The path of an idea

```mermaid
flowchart LR
  idea([Your idea]) --> research[Research<br>2-6 recorded sources]
  research --> tech[Technology<br>weighted comparison]
  tech --> org[Organisation<br>for this product]
  org --> train[Training<br>skills ranked by stars]
  train --> drafts[Drafts<br>claims with a source]
  drafts --> report[/Report/]
  report --> you{You approve<br>this exact content}
  you -->|yes| build[Build]
  build --> run[Run in isolation<br>steps, tests, pictures]
  run --> judge[Independent<br>evaluation]
  judge -->|not accepted, up to three times| build
  judge --> result[/Files, evidence<br>and verdicts/]
```

## The parts

```mermaid
flowchart TB
  subgraph session [Session in Claude Code]
    director[Director]
  end
  subgraph runtime [Runtime in Python, no dependencies]
    mcp[MCP server of the project]
    workflow[Workflow runner<br>plans, checkpoints, retries]
    hr[Human Resources<br>ranking, trials]
    checks[Validators<br>and evaluator]
  end
  subgraph people [Employees: text in, text out]
    writers[Authors]
    heads[Heads]
    evaluator[Evaluator]
  end
  subgraph box [Bubblewrap: no network, no files of yours]
    tools[Godot, Chromium,<br>OpenSCAD, Python, Node]
  end
  records[(Project folder<br>JSON, SQLite, HTML)]
  office[3D office]
  director -->|run_workflow<br>company_hr<br>company_skills| mcp
  mcp --> workflow & hr
  workflow --> writers & heads
  hr --> evaluator
  workflow --> checks
  checks --> tools & evaluator
  workflow & hr --> records
  records --> office
```

| Part | Files in `src/aifactory/` | Responsibility |
| --- | --- | --- |
| Command line | `cli.py`, `settings.py` | what the owner does; configuration read once |
| Projects | `projects.py`, `project_memory.py`, `project_skills.py` | separate folders, sessions, permissions, memory and skills |
| Session tools | `mcp_server.py`, `publication_guard.py`, `floor_hook.py` | what the Director can ask for, and the hooks |
| Company | `company.py`, `organization.py`, `config/company.json` | employees, departments and the design for each idea |
| Work | `venture.py`, `local_workflow.py`, `scheduler.py`, `checkpoints.py` | plan, order, receipts, pauses, one limited repair |
| Models | `providers.py`, `profiles.py`, `adapters/` | who answers for each role, limits and fallback |
| Human Resources | `hr.py`, `skill_ranking.py`, `skill_acquisition.py`, `skill_policy.py`, `assessment.py`, `consult.py` | hiring, ranking, review, trials, evaluation |
| Products | `platforms.py`, `toolchains.py`, `deliverables.py`, `product_build.py`, `broker/` | choice of technology, types of files, build and isolation |
| Seeing it | `floor.py`, `hr_report.py`, `reporting/` | office and reports |

## Decisions that explain the rest

**The model proposes, a program disposes.** Employees have no tools. They receive a bounded prompt and answer JSON or one file. Python
checks format, citations, size, forbidden content and order, and writes the records. A model cannot mark its own work as verified.

**Levels instead of "done".** `generated`, `static-valid` and `functionally-verified` are different facts. Only a check that ran in the real
tool gives the last one.

**A result nobody knows is not repeated.** Before each request the task is written as claimed. If the process dies or the connection is
lost, the task stays blocked instead of being sent twice. Certain refusals (login, quota) pause and continue.

**The code being checked is never the judge.** A service runs in an isolation of its own and only answers; the requests, the comparison and
the record are made outside. Games and pages are played by our program, which signs its report with a key they cannot read.

**Approval by content.** Approving signs the digest of the drafts, the plan and the skills in use. If anything changes, the approval no
longer applies.

**The reviewers do not hear the author.** They receive requirements and criteria fixed beforehand, pictures, measured steps and files,
each one only what its job needs, and Python checks every proof they give. Up to three improvements, limited to the files that failed;
the best verified version is kept. The department gives an opinion; the founder decides to keep it, improve it again or stop, and that decision is recorded beside the verdict, never instead of it.

**Correcting is cheaper than starting again.** `venture reopen` keeps the old plan and its receipts. A new plan asks a model again only when
the exact prompt changed.

**Everything of a project is in its folder.** No database, service or shared memory. You can read, copy or delete it.

## States of a task

```mermaid
stateDiagram-v2
  [*] --> pending
  pending --> claimed: request written
  claimed --> proposed: valid answer
  claimed --> repair: small defect, once
  repair --> proposed
  repair --> blocked: defect remains
  claimed --> paused: certain refusal
  paused --> pending: cause solved
  claimed --> blocked: unknown result
  proposed --> [*]
```

## Trust boundaries

- **You**: configuration, approvals and keys. Project sessions cannot read the folder where approvals are kept with Claude's file tools, nor
  use the owner's commands.
- **Director**: a Claude Code session with your permissions. In the default mode it asks.
- **Employees**: no tools, no files, no network of their own.
- **Generated code**: only inside Bubblewrap.
- **Web pages, skills, generated files**: data. See [SECURITY.md](../SECURITY.md) for what this does and does not protect.
