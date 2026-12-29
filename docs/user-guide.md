# User guide

## From an idea to something you can open

```bash
aifactory new "I want to create an original 2D space exploration game for PC"
```

A Claude Code session opens in a new, independent project. Its Director works through these steps and stops only when it needs you:

1. **Research** with 2 to 6 recorded sources.
2. **Technology**: compares real options for the place where your customer will use the product, with what this machine can do.
3. **Organisation**: departments and employees for this product, not a fixed list.
4. **Training**: looks for published skills for what nobody knows yet, ranks them by GitHub stars, reads them and keeps what fits.
5. **Drafts**: every employee writes short decisions with their source.
6. **Plan** of what would be built, with the level that each file can reach. If two drafts contradict each other, the Director corrects the
   organisation, at most twice; unchanged work is reused and the report says what changed and why.

Every plan answers six questions or says why one waits: who needs it first, which alternatives exist, price and costs, the first customers, how it is
delivered and kept working, and which rules apply. The report has a table with who answers each one. A question about money answered without a figure
stops the approval.

Then it waits. The report is in Spanish or English, like your idea. You read `ventures/<name>/report.html` and decide.

## Approve and build

The report shows a phrase that contains the digest of exactly what you read. In your own terminal:

```bash
aifactory approve <project> <venture> --phrase "APPROVE MVP <venture> <digest>"
aifactory build <project> <venture>
```

You can also approve and tell the Director to go on. The build writes the files, opens them in the real tool inside the isolation, plays
the steps that were declared beforehand, takes pictures, and has them judged by an employee who did not make them. What fails is
corrected, only in the files that failed, up to three times; each time the product is compared with the best version so far, and
the best one is what you get. `aifactory quality` writes a page with the requirements, the scores, each iteration and what is
still open. Then the decision is yours: keep it as it is with `aifactory accept <project> <slug>` (if the department did not consider it ready it
asks you for a note and the report says so), stop, or ask for one more improvement of only what is open, as many times as you want:

```bash
aifactory improve <project> <venture>
```

If a build stops because one file could not be written, run `aifactory build <project> <venture>` again: it asks only for what is missing, up to twice
more. A generation with an unknown result is never repeated like that, because it may have been made and charged.

The report keeps the scores of every look. For each file it says:

| Level | Meaning |
| --- | --- |
| `generated` | the file exists |
| `static-valid` | its structure is correct |
| `functionally-verified` | its tests or its steps passed in the real tool |
| accepted, prototype or not ready, by the quality department | reviewers who did not make it checked the obligatory requirements and scored up to nine dimensions |
| kept by you | your own decision with `aifactory accept <project> <slug>`, recorded beside the verdict |

A web page is used twice, on a desktop and on a phone, with the same steps.

None of them replaces the review of a professional where one is needed.

### Use what was built

Everything is in `ventures/<name>/build/product/`:

- **A page or a document**: open the file.
- **A game**: `build/native/` has the program for Windows and Linux when the export templates are installed
  (`aifactory run <project> hr -- tool install godot-templates`, 1.3 GB). Ship `GODOT-LICENSES.txt` with it.
- **A service**: start its server in that folder and open the address it prints.

  ```bash
  python3 serve.py bookings.py bookings.html --demo
  ```

  `python3 serve.py bookings.py --check checks.json` repeats the requests that proved it, with a database of its own that disappears at the end.

  The generated file runs inside Bubblewrap, apart from your files, and its data stays in `service-data/`. It has no real sign-in and listens
  only on your machine: it is a sample to try, not something to put on the Internet.

## Talk to Human Resources

Inside the session, in your own words and language:

| You write | What happens |
| --- | --- |
| "HR, hire a senior 2D combat designer with gamepad experience. I want a playable prototype" | profile, search for skills, practical test and independent evaluation |
| "HR, train our artist in lighting and shaders" | compares what they know with the best published skills; a new one replaces the old one only if it passes the test |
| "Add this skill to the inventory person: https://github.com/..." | installs exactly that one, recorded as your choice |
| "What team do I have, what has each one done and what is missing?" | the real state, from the records |
| "Replace this specialist" or "go back to the previous version of that skill" | history is kept and can be undone; going back is refused when there is no earlier version |
| "Does that skill really make this person better?" | the same sample with and without it, judged blind; the answer may be no |
| "Which platform suits this, and why?" | weighted comparison with the state of your machine |

Hiring or training never starts a venture or a build.

## Everyday commands

```bash
aifactory list                         # your projects
aifactory resume <project>             # continue: id, start of the id or name
aifactory employees                    # who works here and what they did
aifactory departments
aifactory skills                       # what they know and what waits for you
aifactory office                       # prints the address of the 3D office again; needs aifactory setup
aifactory report                       # HTML report of the company
aifactory quality <project>  # one project: requirements, scores, iterations, skills, consumption
aifactory quality --all      # all projects in one report
aifactory accept <project> <venture>   # keep a judged build as it is; your decision, beside the verdict
aifactory revert <project> <venture>   # go back to an earlier inspected version
aifactory work <project> <venture>     # continue planned work without a session
```

You do not need `aifactory office` to start: `aifactory new` and `resume` open the office of that project, and the session shows its address with your
first words. Each project has its own address, and its browser tab has the name of the project.

With one project, or inside its folder, you do not need to name it, except in `approve`, `build`, `improve`, `accept`, `revert`, `reopen`, `work` and `run`.

## Skills that wait for you

A skill with programs, or without a clear licence, is not given to anybody until you decide:

```bash
aifactory skills <project>
aifactory skills <project> --approve <skill> --approval <value>
```

Read the folder it shows first. The value covers the exact content, so nobody can change it in between.

## Autonomy

`autonomy = "ask"`, the default: Claude Code asks before commands and changes; only the factory's own tools and
the `drafts/` folder of the project, where the Director leaves what it gives them, are allowed beforehand.

`autonomy = "autonomous"`: routine work never asks and there is no sandbox around the Director's commands. It is comfortable for
long work and it means that you trust that session with your user account. Publishing, deploying, buying and approving stay with you in
both.

## Where everything is

```text
~/ai-venture-factory/projects/<project>/
  ventures/<venture>/   report.html, evidence, plan, build/ with files, pictures and results
  hr/                   people, searches with their ranking, trials, technology decisions
  skills/               what each employee knows, with versions
  memory/               notes of this project
  metrics/              consumption
```

To keep a project, copy its folder. To remove it, delete its folder.
