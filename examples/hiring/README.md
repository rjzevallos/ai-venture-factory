# Hiring and training

Two real conversations with Human Resources, on 23 December 2026. Stars were read from GitHub at that moment.

## A new specialist

> RRHH, contrata un especialista sénior en Unity y C# con experiencia en inteligencia artificial para NPC y optimización gráfica.
>
> *(HR, hire a senior Unity and C# specialist with experience in artificial intelligence for NPCs and graphics optimisation.)*

Nobody in the company covered it, so a new department and a new person were created. For each competency the published skills were ordered by the stars
of their repository and read in that order until one fitted:

| Competency | Chosen | Stars | Licence | With more stars, and why not |
| --- | --- | --- | --- | --- |
| Gameplay architecture in C# | `scenario-labs/skills`: scenario-unity-architecture | 5,995 | MIT | unity-csharp-scripting (17,568): a general guide |
| Navigation of NPCs | `gamedev-skills/awesome-gamedev-agent-skills`: unity-navmesh | 17,568 | Apache-2.0 | game-ai (54,573): several skills with that name in its repository |
| Decisions and perception | `nice-wolf-studio/unity-claude-skills`: unity-state-machines | 41 | MIT | unity-navmesh (17,570): it teaches pathfinding; game-developer (12,773): too general |
| Graphics optimisation | `scenario-labs/skills`: scenario-unity-rendering-lighting | 5,995 | MIT | game-developer (12,773): a general guide |

The third ranking is marked as incomplete, because GitHub did not answer some of the queries. The Director had added that competency when it read that the
chosen navigation skill did not teach how an NPC decides.

**The test.** Unity needs an account and a licence that only its owner can accept, so nothing could be compiled there. The specialist wrote the code of a
guard that patrols, detects, chases, searches and returns, and a graphics budget for twenty of them. Another employee judged both: ten of ten criteria,
3 of 5 in function and in experience, no score for appearance. The report says it plainly: hired, and *the code has not been compiled or run*.

The two documents are in [product/](product/). They contain C#, as text.

## An external skill for somebody who already works here

> RRHH, añade esta skill a nuestra desarrolladora de interfaces: https://github.com/anthropics/skills, la que se llama frontend-design. (...) que repita su
> última muestra con ella y compárame el antes y el después.
>
> *(HR, add this skill to our interface developer (...) have them repeat their last sample with it and compare before and after.)*

The skill was read, reviewed and fixed at one commit (`719bc4d7`, Apache-2.0), and given only to that person. The same sample, made again from nothing:

| | Before | After |
| --- | --- | --- |
| Function | 4 | 4 |
| Appearance | 3 | 3 |
| Experience | 3 | 3 |

| Before | After |
| --- | --- |
| ![The sample before the skill](pictures/before.png) | ![The sample after the skill](pictures/after.png) |

The answer was honest: it was used, *but it did not improve their scores*. One sample of each kind does not say more than that.

> RRHH, no me convence: quita a esa persona la skill frontend-design y vuelve a dejarla con las que tenía antes.

The skill was taken away. The digest of the file that describes the whole team went back to exactly the same value as before adding it, while the
history kept both decisions.
