# Contributing

Thank you for helping. Small, complete changes are the easiest to accept: one behaviour with its test and its documentation.

## Prepare

You need Linux or WSL2, Python 3.11 or later, Git and, for some tests, Node.js 22.20 and Bubblewrap. The runtime uses only the standard
library, and we want to keep it that way.

```bash
git clone https://github.com/rjzevallos/ai-venture-factory.git
cd ai-venture-factory
python3 scripts/run_tests.py          # offline: no account, key, model or network
PYTHONPATH=src python3 -m aifactory.cli doctor
```

`PYTHONPATH=src python3 -m aifactory.cli ...` runs your copy without installing it. A file `config/local.toml` in the clone replaces your
personal configuration while you work on it, and Git ignores it.

## Before a pull request

```bash
python3 scripts/run_tests.py          # all the tests; a skipped one says what is missing
python3 scripts/validate_skills.py    # the Agent Skills standard and our own rules
python3 scripts/check_docs.py         # links, commands and private-looking texts of the documentation
uvx ruff check src tests scripts skills
```

- Write the test first and see it fail. Never delete, weaken or skip a test to get a green result.
- Test through the public interface. No real people, companies, keys or projects in the examples: invent them.
- A change of a file in `skills/*/references/` also changes its digest in `config/company.json`: run `python3 scripts/pin_skills.py`.
- Say in the pull request what you tested for real and what is only simulated.

## Tests with real models

They are separate because they use your subscription or your keys:

```bash
aifactory providers --test opus       # one tiny request for each role of a profile
```

## Where things are

See [docs/architecture.md](docs/architecture.md). To add a provider, a tool, a kind of deliverable, a department or a skill, see
[docs/extending.md](docs/extending.md).

By contributing you agree that your work is licensed under Apache-2.0.
