---
name: factory-technology
description: Choose the engine, language, software and platform a product deserves, comparing real options with weighted evidence and what is available on this machine. Use before building anything new, when someone asks "should I use X or Y", when a game, app, 3D model, print, service or AI product needs its tools, or when a previous version was made with the wrong technology.
license: Apache-2.0
compatibility: The scoring script needs Python 3.9+.
metadata:
  author: rjzevallos
  version: "1.0.0"
---

# Technology choice

The usual mistake is to build a web page because it is the easiest thing to generate. Start from where the customer opens,
holds or installs the product, and work back to the program that produces it.

## Inputs

- What the product is and where it will be used.
- Constraints: budget, licences, team, deadline, existing systems.
- The machine: what is installed and what may be installed.

## Steps

1. **Destination.** Write the exact thing the customer receives: "a Windows executable from a store", "an STL that a 0.4 mm
   printer can print", "a phone app that works offline".
2. **Options.** At least three that professionals of that craft use for that destination. Search for it; do not trust memory for
   versions, prices or licences.
3. **Criteria and weights** before any score. Usual ones: destination fit, export, fidelity, speed of iteration, performance,
   integration, maintenance, licence, budget, state of this machine. Weights add up to 100 and follow this product.
4. **Score** 0-5 with a reason that can be checked: a source, a detected version, a test you ran. Unknown is a low score.
   Read [references/choosing.md](references/choosing.md).
5. **Blockers** are not low scores. No export to the destination, a licence nobody accepted or a cost outside the budget discard
   the option.
6. **Compute** instead of guessing: `python3 <this skill>/scripts/score.py matrix.json`. It also says whether the winner changes when one
   weight changes; a fragile winner needs a small test.
7. **Prove the chain** with a tiny example: create, build, export, open. If a step cannot run here, write that the choice is not
   verified here and what is missing.

## Output

`technology.md` with the destination, the matrix, the winner, what was discarded and why, cost, risks, the state of the chain on
this machine, and the test that would change the decision.

## Acceptance criteria

- Three or more real options, and none added only to lose.
- Every score has a reason; every price and licence has a source and a date.
- The chain was tried, or the text says which step was not.
- Nothing that needs a payment, an account or a licence was accepted for the owner.

## With the runtime

`company_hr` `platform` compares the options, adds what is detected on the machine and installs the free tool that wins (today Godot,
OpenSCAD and Chromium have a verified chain). `tools` lists the state of each one.

## Example

"An original 2D space exploration game for PC."

Destination: a desktop executable with keyboard and gamepad. Options: Godot, Unity, a browser engine. The browser loses on
destination, not on difficulty. Unity needs an account and an accepted licence that only the owner can give, so on this machine it
is a blocker today. Godot wins with the free chain proved: project, headless run, Linux export.
