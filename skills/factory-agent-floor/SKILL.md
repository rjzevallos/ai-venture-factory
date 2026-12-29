---
name: factory-agent-floor
description: Show who is working on what in an AI company - as a 3D office with the aifactory runtime and Agent Floor, or as a plain status board without them. Use when someone wants to see the office, watch the agents, know what each employee is doing, or when the office does not open or shows wrong states.
license: Apache-2.0
compatibility: The 3D office needs the aifactory runtime, Node.js 22.20+ and the optional Agent Floor component. The status board works anywhere.
metadata:
  author: rjzevallos
  version: "1.0.0"
---

# Agent Floor

The office only observes. It never starts, stops or influences anybody, and a broken office never blocks the work.

## Inputs

- The project, if there are several: `aifactory list`.
- In skills mode, the files `team.md` and the drafts of the project.

## With the runtime

1. `aifactory doctor` says if the "3D office" is ready. If it is missing, the owner runs `aifactory setup`: it downloads Agent Floor
   (MIT, by its own authors) at one reviewed commit and builds it on that machine.
2. `aifactory new "<idea>"` and `aifactory resume <project>` open it by themselves. With the first words of the owner, the session shows
   them a private address to copy into their browser. It works only on that machine and is not shared.
   Lost it? `aifactory office <project>`, in another terminal, prints it again.
3. Each room is a department and each person an employee, with the model that works for them. Their states come from recorded
   events: waiting, working, finished, blocked.
4. Every project has an office of its own, with its own address: four open projects are four companies, and each browser tab has the
   name of its project. `aifactory office <project> --close` closes one. It also closes after twelve hours without
   visitors or events. Nothing is lost: the state is in the records of the project.

From a project session you cannot open it nor see its address; tell the owner the command.

| What you see | Cause | What to do |
| --- | --- | --- |
| "aifactory setup" is asked for | the component is not installed | the owner runs it once |
| The page does not load | Node is older than 22.20 or the office was closed | `aifactory doctor`, then open it again for a new address |
| Everybody waits | no task has started | look at the state of the venture; the office shows events, it does not invent them |

## Without the runtime

There is no 3D office. Give a table made from the files that exist, never from what somebody intends to do:

```markdown
| Employee | Department | Task | State | Evidence |
| Market analyst | Startup | demand | finished 12:40 | drafts/market.md |
| Unity programmer | Games | patrol sample | failed twice | evaluation.md, step 4 |
| Launch manager | Marketing | first message | waiting for: positioning | - |
```

## Output

The command that opens or closes the office for the owner, or the table above with real states.

## Acceptance criteria

- Every state comes from an event or a file with its time.
- Blocked and failed work is visible first.
- The private address is given only to the owner.

## Example

"What is everybody doing?" In a project session, answer with `company_hr` `{"action":"team"}`: names, finished and blocked tasks. Then:
"To see them in the 3D office, run `aifactory office` in your terminal."
