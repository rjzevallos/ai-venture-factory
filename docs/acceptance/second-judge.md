# The second judge, criterion by criterion

The criteria were written before each round and are here as they were: [first round](criteria.md) and [second round](criteria-2.md). The judge was another session of an AI
model, which had not made the work, read the files and the pictures and quoted its proof. `*` marks an obligatory criterion.

**yes** met · **part** met in part · **no** not met · **-** does not apply

## Common criteria

| Case | C1* | C2* | C3* | C4* | C5 | C6 | Obligatory of the case |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A. Space game | yes | yes | yes | yes | yes | yes | A1 yes, A2 **no**, A3 yes, A4 part |
| B. Workshops, first service | yes | yes | yes | part | yes | yes | B1 part, B2 part, B3 yes, B4 part |
| B. Workshops, second round | yes | yes | yes | yes | yes | yes | B1 yes, B2 yes, B3 yes, B4 part |
| C. House | yes | yes | yes | part | yes | yes | C1h **no**, C2h yes, C3h part, C4h yes |
| D. Organisers, first round | yes | yes | yes | **no** | yes | yes | D1 part, D2 **no**, D3 yes, D4 part, D6 yes |
| D. Organisers, second round | yes | part | yes | yes | yes | yes | D1 yes, D2 part, D3 part, D4 yes, D6 yes |
| E. Speech, first round | yes | yes | yes | **no** | yes | part | E1 part, E2 **no**, E3 yes, E4 yes |
| E. Speech, second round | yes | yes | yes | **no** | yes | yes | E1 part, E2 yes, E3 yes, E4 yes |
| F. Unity specialist | - | - | **no** | **no** | part | yes | F1 yes, F2 yes, F3 yes, F4 yes |
| G. External skill | - | - | yes | **no** | yes | yes | G1 yes, G2 yes, G3 part |
| H. Board game | yes | yes | yes | part | yes | yes | H1 yes, H2 yes, H3 part, H4 yes, H7 part |

## Criteria that were not obligatory

| Case | Verdict |
| --- | --- |
| A. Space game | A5 yes, A6 part (sparks and shots are plain shapes), A7 yes |
| B. Workshops | first service: B5 part, B6 **no**; second round: both yes |
| C. House | C5h yes |
| D. Organisers | D5 part in the first round, yes in the second |
| E. Speech | E5 **no** in the first round, yes in the second |
| H. Board game | H5 part (one card is clearly the best), H6 yes |

## After the verdict

- C4 failed in several cases because the reports mixed two languages or showed internal codes. The program that writes them was corrected; only A, B and D were judged again with it.
- F failed C3 because a skill that had only been read was called "verified". The report now says "judged on paper, nothing was run".
- B4: a service is now delivered with its checks, `serve.py --check checks.json`. The case was not run again after that.
