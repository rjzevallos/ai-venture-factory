---
name: factory-quality
description: Judge work made by somebody else - game, app, page, 3D model, document, code, research - against criteria fixed beforehand, with pictures, measured steps and files as evidence. Use to review a deliverable or an existing page, evaluate an AI agent's output, decide if a prototype can be shown, compare before and after a correction, or when something "is finished" but looks poor.
license: Apache-2.0
compatibility: Best with an agent that can run the product and look at screenshots.
metadata:
  author: rjzevallos
  version: "1.0.0"
---

# Quality

Whoever made it does not judge it. In Claude Code start a sub-agent with only the criteria and the result: not the conversation, not
the explanations of the author. If you cannot start one, write "not independent" next to the verdict.

## Inputs

- The criteria, written before the work existed. If there are none, write them now from the request, and say that they came late.
- The result itself and a way to run it.

## Steps

1. **Fix the criteria**: 3-8 sentences that a stranger can check. Mark the ones without which it cannot be accepted.
2. **Run it as a customer.** Take pictures at fixed moments: start, main action, error, end, small screen. Write down each step
   with what you expected and what happened. [references/evidence.md](references/evidence.md) says what counts as proof.
3. **Judge** with [references/evaluating.md](references/evaluating.md), pictures first.
4. **Score** the dimensions that apply, 0-5, each with a piece of evidence: function, visual quality, experience, meets the request,
   technical soundness, performance, accessibility, right tools, use for the customer.
5. **Decide**: accepted, accepted with changes, or not accepted. One failed obligatory criterion is "not accepted", whatever the average.
6. **One correction.** For each failure: the cause, the single change with the most effect, the file. Then repeat the same steps and
   put both results side by side.

## Output

`evaluation.md`:

```markdown
| Criterion | Before | After | Evidence |
| Ship visible against background | no | yes | shot-1.png, shot-4.png |
| Restart works after a crash | no | no | step 7: score keeps the old value |
Scores: function 2 -> 3, visual 1 -> 3, experience 2 -> 3. Decision: not accepted (restart).
Not judged: sound (no audio on this machine).
```

## Acceptance criteria

- No score without a picture, a measured step or a line of a file.
- What could not be judged is listed; it never counts as good.
- Failures of the first round stay in the document.
- The criteria are the same before and after.

## Warning signs

Boxes and circles where the customer expects a ship. A dashboard with invented figures. Buttons that do nothing. A document that
repeats the request in other words. A page delivered instead of the product. "Tests passed" without the output.

## With the runtime

`company_hr` `trial` evaluates one person with one evaluator. A build is judged by a quality department, and only the reviewers that
the product needs take part:

| Reviewer | Judges | Method |
| --- | --- | --- |
| Product acceptance | the obligatory requirements, written before building from the founder's words, their own criteria and the practice of the craft | [references/quality-acceptance.md](references/quality-acceptance.md) |
| Functional QA | function, from measured steps and tests | [references/quality-functional.md](references/quality-functional.md) |
| Visual | visual quality and originality, only from pictures | [references/quality-visual.md](references/quality-visual.md) |
| UX | experience of a new user | [references/quality-ux.md](references/quality-ux.md) |
| Technical | performance, maintainability and fit of the technology | [references/quality-technical.md](references/quality-technical.md) |
| Domain expert | coherence of the product in its own craft | [references/quality-domain.md](references/quality-domain.md) |
| Regression | what passed before still passes; plain comparison, no model | [references/quality-regression.md](references/quality-regression.md) |
| Head of Quality | causes of each deficiency and who corrects it | [references/quality-head.md](references/quality-head.md) |

Two levels. Level 1: every obligatory requirement is met, with a proof that Python checks (a passed step or test, a verbatim quote, a
picture that was shown, a measured number); a file that only contains the code proves nothing. Level 2: nine dimensions from 1 to 5,
floor 3 and target 4 each, never averaged. Accepted means both. Below that the build improves itself up to three times, changes strategy
when a correction does not help, keeps the best verified version and stores every verdict.

## Example

A flight game passes its tests: the ship moves. The pictures show a white triangle on black. Function 3, visual 1, experience 2: not
accepted. Main cause: nobody in the team masters visual effects. The correction is a specialist, not more hours of the same author.
