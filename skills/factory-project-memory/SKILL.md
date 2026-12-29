---
name: factory-project-memory
description: Keep the decisions, sources and lessons of one project so that another session can continue it, without mixing projects. Use after an important decision or correction, at the start of a session about existing work, when someone says "remember", "what did we decide?", "continue where we left off", or before a long context is lost.
license: Apache-2.0
compatibility: The script needs Python 3.9+ and nothing else.
metadata:
  author: rjzevallos
  version: "1.0.0"
---

# Project memory

One memory for each project, inside its folder. There is no search over all projects: what one customer said never appears in the work
of another.

## Inputs

- The folder of the project and, to search, the subject in one or two words.

## What to save

- Decisions with their reason and what was discarded.
- Facts that were hard to find, with their source.
- Mistakes and their real cause.
- What the owner prefers or forbids.
- Where the work stopped and the next step.

Not: secrets, whole files, personal data that the work does not need, or what the files already say.

## Steps

In a project of the runtime use its own store: `./factory project_memory save|search|get`. Otherwise use the script, from the folder of
the project. It writes `.factory/memory.jsonl` there and nowhere else. Add `.factory/` to `.gitignore` if the project is shared.

```bash
python3 <this skill>/scripts/memory.py save "Engine: Godot" --topic technology <<'TEXT'
Chosen on 2026-12-23 over Unity (needs an account of the owner) and a browser engine (wrong destination).
TEXT
python3 <this skill>/scripts/memory.py search "engine"
python3 <this skill>/scripts/memory.py list
```

1. **At the start** of a session: `list`, then `search` for the subject. Check that what it says is still true: files change, notes
   do not.
2. **During the work**: save at each decision, not at the end. A note is one fact, with a title you would search for.
3. **When it changes**: save with the same `--topic`. The new note replaces the old one in searches, and the old one stays in the file.
4. **At the end**: a note with topic `next-step`: done, not done, first thing to do.

## Output

Short notes with title, topic, date and content; and at the start of a session, two or three lines of what matters now.

## Acceptance criteria

- Somebody new can continue with the notes and the files.
- Each decision has its reason.
- No secret and no data of another project. The script refuses texts that look like credentials, but it cannot recognise all of them.

## Example

"What did we decide about the price?" -> `search "price"` -> "35 EUR a month per workshop, assumption, test T1 ends on 15 January."
Answer with that, with its date, and say that it is an assumption.
