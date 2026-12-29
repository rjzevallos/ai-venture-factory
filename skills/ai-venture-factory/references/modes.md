# Skills mode and full runtime

| | Skills only | Full runtime (`aifactory`) |
| --- | --- | --- |
| Installation | `npx skills add` or copying folders | the Claude Code plugin, which asks first, or clone and `./install.sh` |
| Works on | any system where your agent runs | Linux and Windows with WSL2 |
| Who does the work | your session, playing roles or starting sub-agents | separate employees, each with its own prompt, skills and receipt |
| Choosing skills | you search and compare | ranked by real GitHub stars at one exact commit, with licence and content checks |
| Generated code | runs with your permissions if you run it | runs only inside an isolated environment, after the founder approved |
| Interruptions | you continue from the files | accepted work is stored and never repeated |
| Independent evaluation | a fresh context, if you start one | an employee that never sees the author's explanations, with pictures and measured steps |
| Models | the one of your session | Director, employees, evaluator and fallback can be different providers |
| Limits of consumption | none | tokens, generations and concurrency per project |
| 3D office | no | yes, with the optional Agent Floor component |

The skills are the method. The runtime adds the parts that a text cannot guarantee: separation, limits, records and checks
done by a program instead of by the model that did the work.
