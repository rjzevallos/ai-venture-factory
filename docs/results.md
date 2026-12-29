# What was tested, and with what result

Everything here was measured on 23 December 2026, before version 1.0.0, on one computer: Ubuntu 26.04 inside WSL2, Python 3.14, Node 24,
Claude Code with Claude Opus 5.6. Nobody else has used this program yet, and there are no users or benchmarks to show.

## Two kinds of evidence

| | Real | Simulated |
| --- | --- | --- |
| The cases below | model, web research, GitHub stars, tools and pictures | nothing |
| The 493 automatic tests | isolation, files, servers, Chromium, Godot and OpenSCAD | the models: answers written beforehand, or a local server that plays the part of a provider |

The automatic tests prove that the program obeys its rules. They say nothing about how good the work of a model is; the cases do, and only for
these requests, one run per round.

## Automatic tests

| Where | Passed | Failed | Skipped |
| --- | --- | --- | --- |
| With Chromium, Godot and OpenSCAD | 493 | 0 | 0 |
| In an account without them | 480 | 0 | 13, which need those tools |

The 493 tests also pass with Python 3.11 and 3.13.

The workflow for GitHub Actions is written and checked with actionlint, but it has not run on GitHub yet.

## The cases

Every case is one sentence from the founder in a new project, the approval of the plan, the build and, where it says so, extra corrections
(`aifactory improve <project> <venture>`). The criteria were written and fixed before each round. Scores go from 0 to 5, are given by an employee
that did not make the work, and 3 is the minimum.

### Final state

| Case | Evaluator of the factory | Steps in the real tool | Function | Appearance | Experience |
| --- | --- | --- | --- | --- | --- |
| [A. Space exploration game](../examples/space-game/) | accepted after three corrections | 12 of 12 | 3 | 3 | 3 |
| [B. Appointments for workshops](../examples/workshop-saas/), second round | accepted after one correction | 24 of 24 | 4 | 3 | 3 |
| B. Appointments for workshops, first round | **not accepted**: one criterion without evidence | 20 of 20 | 4 | 3 | 3 |
| [C. Conceptual house](../examples/compact-house/) | accepted after one correction | 6 of 6 measurements | 4 | 3 | 3 |
| D. Modular organisers, first round | accepted after two corrections | 16 of 16 | 4 | 3 | 3 |
| [D. Modular organisers](../examples/desk-organisers/), second round | accepted after two corrections | 17 of 17 | 3 | 3 | 3 |
| [E. Speech recognition](../examples/speech-lab/), first round | accepted after one correction | 21 of 21 | 3 | 3 | 3 |
| E. Speech recognition, second round | **not accepted** after three corrections | 23 of 23 | 3 | 3 | 3 |
| [F. Unity specialist](../examples/hiring/) | hired; the code was not compiled | none possible here | 3 | - | 3 |
| [G. External skill](../examples/hiring/#an-external-skill-for-somebody-who-already-works-here) | added, tried and taken away | 2 of 2 in both samples | 4 | 3 | 3 |
| [H. Board game](../examples/reef-board-game/), the idea nobody had tried | **not accepted** after three corrections | 25 unit tests | 4 | 3 | 3 |

**No product passed everything at the first look.** The independent evaluation and the corrections took them to the minimum, and none went beyond 4.
They are small samples and not finished products.

Two things to know about the second round. The limit fixed beforehand was two corrections; E and H got a third one, and neither was accepted anyway. And in E a fault of our own
page visitor blamed a page that worked, and made it be corrected for nothing: the case was put back to the state before that fault and went on from there.

### Two judges, not one

The evaluator above belongs to the factory and only judges what the plan promised. After the first round, another reviewer compared cases B to G with the criteria fixed
beforehand (A was still being built and was judged later), and was stricter: **none of those six met every obligatory criterion as written.** Plans could leave out costs, sales channel, logistics or operation and nobody noticed; reports mixed
two languages; and a skill that had only been read was called verified.

The program was corrected, and there was a second round: the same sentence for B, D and E, from nothing, and one idea that nobody had tried, H. The gaps
of B, D and E had been read before correcting, so they show that those gaps are closed; H is the fairer test.

This is how the obligatory criteria stand, according to that second judge:

| Case | Obligatory criteria met | The others |
| --- | --- | --- |
| A. Space game | 6 of 8 | no brake; the ship does not look different when it is improved (partly) |
| B. Workshops, second round | 7 of 8 | the product did not bring its tests (partly) |
| C. House, first round | 5 of 8 | useful area; partitions over the living room without a beam (partly); report in two languages (partly) |
| D. Organisers, second round | 6 of 9 | the cost table and the guide disagree, a source is cited with another name and the tone of the brand is missing (all partly) |
| E. Speech, second round | 6 of 8 | nobody in charge of the product in the team (partly); a reason was shown as an internal code |
| F. Unity specialist, first round | 4 of 6 | "verified" where the code was only read; report in English |
| G. External skill, first round | 3 of 5 | there was no earlier version to go back to (partly); report in English |
| H. Board game | 6 of 9 | the win rate is not stated in a document, the name is not said to be unchecked, and a criterion was shown in English (all partly) |

In the first round, B, D and E had met 4 of 8, 5 of 9 and 5 of 8. **No case has every obligatory criterion met, so this is not a clean pass**, and the tables say where.

[Every criterion, one by one](acceptance/second-judge.md)

### Criteria that are still not met as written

- **A.** The game has no key to brake: the ship only loses speed by itself.
- **C.** The criterion asked for 108-132 m² of *useful* area. The house has 120 m² of gross area and 97 m² useful.
- **D.** The costs of the table and of the guide are different. The evaluator saw it and accepted the product; since then the agreement between files is a criterion.
- **E.** The second version meets the plan of data, consent, licence and error rates that the first one lacked, but it was not accepted: its protocol and its service contradict each
  other, and **its page never asked its service**: it kept the samples in memory and lost them when it was loaded again. Every step passed and only the second judge saw it. The
  program now counts the requests, and a page that never uses its service is an error. The example of this repository is the first version, whose page does use it.
- **H.** Not accepted: two documents give different advice if too few families reserve the game. The easy mode that the rules recommend for the first game is won
  almost always.
- **B, F, G.** What was missing in them is corrected in the program (the checks travel with the product, "judged on paper, nothing was run", reports in one language), but
  those cases were not run again after that correction.
- **Known limit.** Employees receive the claims with the number of their source, not its address, so a document may say that a figure has no source when the plan does record it.

## What the cases taught us about the program

These defects were found only by working for real. All are corrected, each with its automatic test.

- Our visitor of web pages clicked while the page was still scrolling, took "zero elements" for an error and read a refused appointment (409) as a broken page.
- A message of OpenSCAD about its camera was taken for an error, and it blocked a correction that the evaluator itself had asked for.
- The only correction was spent on errors before the evaluator had looked. Now errors and quality have separate corrections.
- A file could not grow beyond 40 KB, and one refused correction stopped the others.
- The evaluator did not receive the drawings as pictures nor the results of the unit tests, and phones were photographed but not used.
- A plan could not be corrected once drafted. Reopening a plan was born there, and it pays only for the drafts that change.
- The first service was a page that only pretended to save data. The type `service/python-app` exists because of that case.
- The visitor of pages broke with pages of 65 to 130 KB served by a service, and blamed the page. Its own faults are now said as such.
- A page could pass every step without ever asking its service. Its requests are counted now.
- A plan could be approved and then refused by the builder, because a file had more conditions than one task carried. That is checked before the approval.
- Whoever corrected a file did not see the ones it had to agree with, and one correction contradicted another file.
- A page that sent "nothing" to its service with `null` was refused by our server.
- One published skill with an example that looks like a credential stopped the search for a whole competency.

## Independent reviews

Eight reviewers who had not written the code looked at architecture, security and privacy, installation, skills, licences, documentation, user experience and real
operation. They were other sessions of an AI model, not people. Every blocking finding was corrected and checked a second time.

## Consumption

| Case | Generations of employees and evaluator | Input tokens | Output tokens | Director: turns | New input | From cache | Output |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A. Space game | 91 | 2,187,564 | 478,736 | 87 | 310,808 | 4,367,377 | 57,121 |
| B. Workshops, first service | 23 | 314,308 | 126,700 | 46 | 144,386 | 2,091,581 | 23,756 |
| B. Workshops, page only; and G | 10 | 75,871 | 26,287 | 50 | 157,750 | 1,460,790 | 22,130 |
| B. Workshops, second round | 26 | 257,430 | 88,876 | 38 | 121,334 | 2,479,918 | 22,713 |
| C. House | 39 | 647,705 | 175,828 | 44 | 127,780 | 1,548,353 | 20,085 |
| D. Organisers, first round | 40 | 612,233 | 175,316 | 54 | 158,237 | 2,044,071 | 26,997 |
| D. Organisers, second round | 58 | 730,854 | 222,830 | 48 | 134,054 | 2,615,669 | 26,755 |
| E. Speech, first round | 47 | 764,699 | 257,193 | 56 | 178,428 | 2,772,749 | 32,809 |
| E. Speech, second round | 63 | 1,292,944 | 380,664 | 50 | 145,330 | 2,502,676 | 33,389 |
| F. Unity hire | 14 | 266,273 | 58,622 | 19 | 45,980 | 563,609 | 7,592 |
| H. Board game | 77 | 1,402,528 | 383,350 | 48 | 144,125 | 2,862,760 | 31,478 |
| **Total** | **488** | **8,552,409** | **2,374,402** | **540** | **1,668,212** | **25,309,553** | **304,825** |

It includes rejected plans, corrections and evaluations. The sessions used a signed-in Claude Code, so there is no price per case to quote.

## Installation

| Checked | How |
| --- | --- |
| Zip, wheel and folder of the repository | installed in empty accounts; `doctor`, `new --no-start`, `list`, update and removal |
| Skills alone | `npx skills add` from a local folder: list, one skill, all thirteen. In a real Claude Code session, four of four requests chose the right skill |
| Reproducible packages | built twice with the same digests |

**Not checked:** other distributions, native Linux without WSL, macOS, Windows without WSL, other architectures than x86-64, and `npx skills add` or `git clone`
from GitHub.

## What nobody has tested

- The real services of Anthropic's API, OpenAI, LM Studio, vLLM or Ollama. Only their protocol, against an imitation.
- The Windows executable of the game on a Windows computer with a graphics card, and the game from beginning to end.
- Speech recognition with a real voice, and any printed part, card or board.
- Unity, Unreal, Blender and FreeCAD: they are detected, not used.
- Any product with real users.
