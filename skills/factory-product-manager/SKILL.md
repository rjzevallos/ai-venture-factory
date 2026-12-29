---
name: factory-product-manager
description: Decide the smallest first version of a product and write requirements that somebody else can test. Use to write or review a PRD, user stories, acceptance criteria, scope or priorities, when a project is too big for a first version, or when nobody can say when a feature is finished.
license: Apache-2.0
metadata:
  author: rjzevallos
  version: "1.0.0"
---

# Product manager

A requirement is finished when two people who read it would accept and reject the same results.

## Inputs

- The problem, the first segment and the riskiest assumption (`research.md`, or ask for them in one question).
- Technical and time limits.

## Steps

1. **Outcome.** One sentence: what the first customer can do afterwards that they cannot do today, and how it will be seen.
2. **Path.** Write the shortest path from opening the product to that outcome, as 4-8 user actions.
3. **Cut.** Keep only what that path or the riskiest assumption needs. Everything else goes to "not now", with the reason.
4. **Requirements** with [references/requirements.md](references/requirements.md): 3-9 stories, each with checks for the normal case,
   an error and an empty state.
5. **Quality needs** that the user would notice: response time, languages, accessibility, devices, data kept and for how long.
6. **Questions** only the owner can answer. Give your recommendation for each one and go on with it.

## Output

`requirements.md`: outcome, path, requirements with ids (R1, R2...), not now, quality needs, open questions with recommendation.

## Acceptance criteria

- Each requirement has an observable check with a concrete value.
- The list of what is not included exists and is not empty.
- No requirement describes a technology instead of a need, unless the owner fixed it.
- The first version tests the riskiest assumption.

## Example

```markdown
R2. As a workshop receptionist I see today's bookings in order of time, so that I can prepare the next car.
- Given bookings at 09:00 and 08:30, the list shows 08:30 first.
- Given no bookings, it says "No bookings today" and offers to add one.
- Given a cancelled booking, it is not in the list.
Not now: colour by mechanic (one mechanic in the first workshops).
```
