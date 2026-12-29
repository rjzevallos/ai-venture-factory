# Extending the factory

For most things you do not need code: ask Human Resources for a department, a person or a skill, and it exists in that project. This page
is about what should exist in every new project.

## A department or an employee

Edit `config/company.json` of your clone:

- a department has `name`, `head`, `origin` and the lists `responsibilities`, `competencies`, `dependencies`, `inputs`, `deliverables` and
  `acceptance`;
- its capability goes in `capabilities`, with the kinds of output it may write;
- each employee has `id`, `department`, `title`, `manager`, `model` (`director`, `worker` or `deterministic`), `responsibilities`, `skills`,
  `tools`, `contract`, `quality` and `escalation`.

```bash
PYTHONPATH=src python3 -m aifactory.company validate
./install.sh
```

Existing projects keep their own company.

## A skill

Create `skills/<name>/SKILL.md` and, for an employee of the runtime, a reference file. Add it to `skills` in `config/company.json` with its
path, version, source and licence. Then:

```bash
python3 scripts/validate_skills.py
python3 scripts/pin_skills.py
```

## A provider

If the server speaks the OpenAI format, `type = "openai-compatible"` in the configuration is enough. For another format, add a class to
`src/aifactory/providers.py` with `path`, `base_url`, `key_env`, `_headers`, `_body` and `_read`, and one entry in `TYPES`. The common part
already takes care of limits, time, sizes, errors and records. Copy the cases of `tests/test_providers.py`: a certain refusal must never look
uncertain, and the opposite either.

## A tool

One call to `register(Adapter(...))` in `src/aifactory/toolchains.py`:

- `detect` says what is on the machine;
- `release`, if it can be installed, has the official address, the size and the SHA-256;
- `types` and `check` open, run and measure files. `check` uses `broker/tool_run.py`, which runs a fixed program inside the isolation;
- `terms` names a condition that only the owner can accept. A tool with `terms` is never installed by itself.

## A kind of deliverable

One entry in `TYPES` of `src/aifactory/deliverables.py`: extension, sizes, the level it can reach and the function that checks its
structure.

## The office

`tools/floor/office.mjs` runs the unmodified Agent Floor server behind a private address and only lets it read. Events come from
`floor/events.jsonl` in the project. `aifactory new` and `resume` open one per project, and the `floor_note` hook shows its address to the
person as a `systemMessage`, which the model does not receive. It closes after twelve hours without visitors or events.
