# Human Resources and quality

## How a skill is chosen

1. The skills of the project and those of skills.sh are searched at the same time, with several phrases per competency.
2. The repositories are ordered by their GitHub stars at that moment. Number of installations is another fact and does not count.
3. They are read in that order, at one exact commit. A security review looks for hidden instructions and programs, and the Skills Scout
   decides if the text really teaches that competency, for that tool and version, quoting a sentence that Python looks up in the text.
4. The one with most stars among those that fit wins. If some data of GitHub is missing, the ranking says that it is incomplete.
   Without a token GitHub allows 60 queries an hour; `GITHUB_TOKEN`, without any permission, raises it to 5,000.

Skills are installed **as reference text**, without their programs. A skill you name yourself is used even if another one has more stars.
An unclear licence waits for your decision.

If nothing fits, an employee writes an original method, and the report says so.

## How somebody is tried out

The criteria are fixed first, with the steps that will be measured. The employee makes a small real sample. The tool opens it in the
isolation, plays the steps and takes pictures. The Talent Evaluator, who did not see how it was made, scores from 0 to 5:

| Score | Meaning |
| --- | --- |
| 1 | placeholder |
| 2 | works but looks unfinished |
| 3 | a professional would show it after minor changes |
| 4 | ready to show |
| 5 | better than what the market offers |

Below 3 in any dimension, or with an obligatory criterion failed, it is not accepted. There is one correction of errors and one of what was rejected. If it fails again, the main
cause is recorded (missing competency, missing tool, unclear criterion or poor execution) and that is what gets solved.

"Accepted" is about that sample, identified by its SHA-256. The report says how each competency was shown: **proven in its real tool**, or
**judged on paper, nothing was run** when the program is not installed here, as with Unity code.

## What is recorded

`hr/` in the project: `ledger.json` (people and requests), `searches/` (rankings), `platforms/` (technology decisions), `trials/` (samples,
pictures and verdicts) and `consult/` (receipts of consumption).

## Limits

- A model without vision cannot judge pictures. The visual part is then recorded as missing evidence, never as good.
- The evaluator is a model too. It is stricter than the author, not infallible.
- A good text does not make an expert: the sample decides.
