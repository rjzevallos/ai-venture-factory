# Making a release

```bash
python3 scripts/run_tests.py
python3 scripts/build_release.py
```

`build_release.py` writes in `dist/`:

| File | Content |
| --- | --- |
| `ai-venture-factory-v<version>.zip` | the repository, ready for `./install.sh` |
| `ai-venture-factory-skills-v<version>.zip` | only the skills |
| `ai-venture-factory-examples-v<version>.zip` | the synthetic examples |
| `ai_venture_factory-<version>-py3-none-any.whl`, `ai_venture_factory-<version>.tar.gz` | Python packages |
| `SHA256SUMS` | digests of all of them |

The files are reproducible: the same commit gives the same bytes, because names are sorted and dates fixed. The wheel and the sdist need
`uv` or the `build` package; `--no-python` leaves them out.

Before publishing:

1. `VERSION` in `src/aifactory/cli.py` and `version` in `pyproject.toml` agree; the build checks both.
2. The build of the CI and yours have the same digests.
3. Install the packages in an empty account: `./install.sh`, `aifactory doctor`, `aifactory new`.
4. Run `aifactory providers --test opus` and one small real project.
5. Read the list of files of the zip once, looking for something that should not be there.
