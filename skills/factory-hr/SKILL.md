---
name: factory-hr
description: Hire, train, test and replace AI specialists for a job described in plain words. Use when someone asks to hire or find an expert ("HR, hire a senior Unity specialist"), asks who should do a task, wants to train an agent, wants to know what a team can do or what it is missing, or when the results of an agent are poor and the cause is not clear.
license: Apache-2.0
compatibility: Works alone in agents that read Agent Skills. With the aifactory runtime the team is stored per project and samples run in isolation.
metadata:
  author: rjzevallos
  version: "1.0.0"
---

# Human Resources

Turn a request in plain words into a specialist who has proved the job with a real sample.

An AI specialist is a profile (what they decide and deliver), one or more skills they really use, the tools those skills
need, and a sample somebody else accepted. A persona text such as "you are a world-class expert" is none of these.

## Inputs

- The request, in the person's own words. Keep it as it was said.
- The current team, if there is one: `team.md`, agent definitions, or `company_hr` with `{"action":"team"}`.

## Steps

1. **Understand the job.** What does the customer finally use? What would a senior of this craft do that a junior gets wrong?
   Read [references/people.md](references/people.md) to write the profile.
2. **Look inside first.** Somebody already trained for this is reused. Somebody close is trained. Hire only for a competency
   that nobody has, or when the person asked for a new specialist. To train is to add the chosen skill to the profile and repeat a sample.
3. **Write the profile**: title, 2-5 competencies that one sample can test, tools, one rule of the craft, and what is out of scope.
4. **Find the skills** for each competency (`factory-skill-discovery` if installed). A skill the person chose is used as chosen;
   you may mention a better one afterwards.
5. **Check the tools** the job needs (`factory-technology`). A Unity specialist without Unity can write scripts, not test them:
   say it now, not at the end.
6. **Test with a sample.** Choose the smallest sample that shows the hard part, and write its acceptance criteria before it is
   made. The new specialist makes it; somebody else judges it (`factory-quality`).
7. **Decide.** Accepted: incorporate and write the record. Not accepted: find the one main cause (missing competency, missing
   tool, unclear criterion or poor execution), correct that, and repeat only the sample. After two failures say it did not work.

## Output

A record per specialist:

```markdown
## Senior NPC programmer
- Asked for: "<exact words of the request>"
- Competencies: behaviour trees; navigation; frame budget
- Skills: <name>, <source>, <exact version or commit>, <licence>, why it won
- Tools: Unity 6 (missing here: only static checks are possible)
- Sample: patrol, chase and return in one scene, 5 criteria, 4 passed
- Failed: the NPC loses the player behind a wall -> trained with <skill>, repeated, passed
- Decision: incorporated on <date> | not incorporated because <reason>
```

## Acceptance criteria

- Every competency is backed by a skill that was read, or is listed as missing.
- The sample was made after its criteria and judged by somebody who did not make it.
- Failed attempts stay in the record.
- "Accepted" speaks about that sample, not about every future job.

## With the runtime

In a project session, `company_hr` does this with stored state: `guide` explains every field, then `hire`, `train`, `trial`,
`compare`, `update`, `replace`, `rollback`, `remove` and `team`. Python keeps the previous version of every employee.

- `compare` gives the same person the same sample twice, with and without one skill, and the same evaluator judges both without
  knowing which is which. The answer can be better, the same, worse or inconclusive: a skill is never assumed to help.
- `rollback` puts back the earlier version of a skill. When there is none it refuses and names `remove`, which takes the skill away.

## Example

"HR, hire a senior Unity and C# specialist with experience in AI for NPCs and graphics optimisation."

Two competencies are easy to confuse here: behaviour (what the NPC decides) and rendering cost (what the frame can afford). One
profile can hold both because the same sample tests them: twenty agents that patrol and chase while the frame time stays under
16 ms. Searches: "unity behavior tree", "unity navmesh agents", "unity profiling draw calls".
