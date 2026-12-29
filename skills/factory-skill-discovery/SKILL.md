---
name: factory-skill-discovery
description: Find, compare, review and install published Agent Skills for one concrete competency, ranked by real GitHub stars and by whether the text really teaches the job. Use when an agent lacks know-how, when someone asks for the best skill for something, wants to add a skill from a repository to an agent, or wants to check if a skill is safe, licensed and up to date.
license: Apache-2.0
compatibility: The ranking script needs Python 3.9+ and access to api.github.com. Searching skills.sh needs Node.js.
metadata:
  author: rjzevallos
  version: "1.0.0"
---

# Skill discovery

Stars tell you what to read first. Reading tells you whether it helps. Both are needed, in that order.

## Inputs

- One competency with its tool and version: "Godot 4 arcade flight", not "games".
- Or one skill that somebody chose: a URL, `owner/repo`, or a name on skills.sh.

## Steps

1. **Look at what is already installed.** A skill that covers the competency and still fits is reused.
2. **Search** with 3-5 phrases: the craft, the program with its name, a synonym that a practitioner uses.
   `npx skills find <words>` searches skills.sh; also search GitHub for repositories with a `SKILL.md`.
3. **Rank** the repositories by real stars, never by the number a page shows:
   `python3 <this skill>/scripts/rank_repos.py owner/repo owner/other` (prints stars, licence, last change, archived). Without a GitHub token
   the limit is 60 requests an hour. When it is reached, say that the ranking is incomplete.
4. **Read** the candidates in that order with [references/judging.md](references/judging.md). Stop at the first that really fits;
   write down why each better-starred one did not.
5. **Check before installing**: licence that allows your use, no hidden instructions, no credentials asked for, and every
   script read line by line. A skill with scripts you have not read is not installed.
6. **Pin it.** Note the exact commit and the SHA-256 of `SKILL.md`. "Latest" is not a version.
7. **Install exactly what you read.** Clone the repository, `git checkout <commit>`, copy only the folder of that skill to
   `.claude/skills/<name>/` and compare the SHA-256 of `SKILL.md`. `npx skills add owner/repo --skill <name>` is quicker, but it takes the
   current state of the repository: compare the SHA-256 afterwards and remove the skill if it is not the one you reviewed.
8. **Prove it is used**: do the same small task with it and compare with the result without it. If nothing changed, remove it.
9. Keep the previous version until the new one has passed its sample. Going back is copying that folder again.

## Output

```markdown
| Skill | Stars | Licence | Last change | Fits | Why |
| owner/a: godot-flight | 1,240 | MIT | 2026-10 | no | Godot 3 only |
| owner/b: arcade-physics | 310 | Apache-2.0 | 2026-12 | yes | "Damp the yaw before adding thrust..." |
Chosen: owner/b @ 4f1c9e2..., sha256 9ab1..., given to: Flight programmer
```

## Acceptance criteria

- Stars come from the GitHub API with the date of the query, or are marked as unknown.
- Each verdict quotes a sentence of the skill.
- Licence and exact commit are recorded. No licence means that all rights are reserved: do not copy it.
- A failed or incomplete search is reported as such.

## With the runtime

`company_hr` `train` does the whole process for one employee and stores the ranking; `company_skills` searches, installs or
writes a skill. Skills with programs or without a clear licence wait for the owner: `aifactory skills <project>`.

## Example

"Add https://github.com/someone/skills (skill: shader-effects) to the technical artist."

It was chosen by a person, so there is no contest: read it, check the licence, pin the commit, install it for that one
employee, repeat their last sample with it, and compare. Only then mention that another one with more stars also fits.
