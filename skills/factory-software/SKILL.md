---
name: factory-software
description: Design, build and verify a first version of a digital product - service, web app, game, tool or data and AI system - from requirements, with the native technology of the craft and tests that really run. Use to plan an architecture, divide work between agents, implement an MVP, review generated code or decide whether something really works.
license: Apache-2.0
compatibility: Works alone in Claude Code and similar agents. With the aifactory runtime generated code runs only inside an isolated environment.
metadata:
  author: rjzevallos
  version: "1.0.0"
---

# Software

Deliver the smallest thing that really runs, in the program or language professionals would use for it. A demo with invented data
behind the buttons is a picture, not a first version.

## Inputs

- `requirements.md` with testable checks and `technology.md` with the chosen stack. If the stack is not decided,
  compare three real options first (`factory-technology` does it, if it is installed) and write why one won.

## Steps

1. **Architecture**: [references/architecture.md](references/architecture.md). Components, data, contracts between parts, risks.
2. **Contract first.** Write the functions, endpoints or signals with exact inputs, outputs and errors. Everybody works against it.
3. **Tests from the requirements** before the implementation, by somebody who will not write it when possible:
   [references/testing.md](references/testing.md).
4. **Implementation** in small files with one responsibility: [references/implementation.md](references/implementation.md).
   Interfaces: [references/interface.md](references/interface.md).
5. **Security**: [references/security.md](references/security.md), before anything runs.
6. **Run it as a user would.** Start it, follow the main path, break it on purpose, start it again. Keep the output of the commands
   and pictures of the screens.
7. **Correct once with evidence**: give the author the failing check and its output, not an opinion. Repeat all the checks after it.

## Output

The source, how to start it in one command, the tests, `results.md` with the commands and their real output, and the list of what
does not work.

## Acceptance criteria

- The start command works from a clean copy.
- Every requirement points to a test or a recorded step; the ones without one are listed as not verified.
- Data survives a restart if the product stores anything.
- No secret in the code, in the tests or in the records.
- "Works" is written only next to a command and its output.

## By type of product

| Product | The first version proves |
| --- | --- |
| Game | one scene: movement, goal, collision, end and restart, at a stable frame rate |
| Service or SaaS | one real path through interface, server and stored data, for two separate users |
| Tool or library | one command or function with documented errors |
| Data or AI system | a measured baseline on held-out data; the model comes after the measure |

## With the runtime

The build phase does this with separate employees: files are checked, run in isolation with their `play` steps, corrected once and
judged by an evaluator. It starts only after the owner approves it: `aifactory approve <project> <venture> --phrase "..."`.

## Example

"Speech recognition for low-resource languages": the first version is not a chat interface. It is a data card (hours, speakers,
licence, consent), a split without shared speakers, a baseline with its word error rate for each group of speakers, and one
improvement measured the same way.
