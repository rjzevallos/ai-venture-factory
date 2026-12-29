---
name: elephant-goldfish
description: Use within Factory Quality to arrange an independent, fresh-context review of a specification, plan, or critical deliverable.
license: Apache-2.0
metadata:
  version: "b60338cdfbccfd2783ada25473513f3b2a20ac5f"
---

# Fresh reviews in Factory Quality

The Director and employees draft with project context. A different reviewer starts a new context and sees only the approved review packet, not the author conversation, hidden memory, or prior verdict. Use the existing Quality department and approved reviewer transport. If a truly fresh reviewer is not available, mark the review pending.

## Inputs

One project, one review target, its criteria and specifically admitted evidence. Use `aifactory quality PROJECT --review-brief architecture --spec design.md --criteria criteria.md` and repeat `--evidence` when needed. Use `--critical` only when the change warrants a second round.

Save the packet with `> packet.json`. Then, in an empty folder, start a reviewer without tools, project or memory. With Claude Code:

```bash
claude -p --tools "" --setting-sources "" --strict-mcp-config --no-session-persistence "Do the review that this packet asks for" < packet.json
```

With another agent, open a new session without tools and give it only the packet. This uses the account of that agent.

## Output

An immutable-by-digest packet for a read-only reviewer, then findings anchored to requirement IDs and source locations. The packet itself records no review, no verdict and no founder approval. The existing Quality workflow remains the owner of the record.

## Acceptance criteria

Use one reviewer and one round for small work. Critical work may use one bounded recheck, focused on unresolved findings. Do not retry unknown outcomes. Keep functional verification and founder decisions separate. Never label the author’s self-review as independent or infer a verdict from text generation alone.

## Example

The Director drafts a plan; the reviewer gets only the plan, acceptance criteria and an admitted test exhibit, and flags an unproven failure path. Quality records the gap rather than approving the plan on the founder’s behalf.

Method adapted from [Elephant-Goldfish Model](https://github.com/google/elephant-goldfish-model/tree/b60338cdfbccfd2783ada25473513f3b2a20ac5f), Apache-2.0. No upstream plugin, agent roster or external CLI is bundled.
