# AI Venture Factory

Maintain a provider-independent, installable Factory skill and runtime. Keep operator maintenance, a venture's Director session, and employee generation separate. The [main skill](skills/ai-venture-factory/SKILL.md) is the user entry point; the Python runtime, not a prompt, owns project boundaries, scheduling, approvals and verification.

## Work in this checkout

1. Check `git status --short --branch`, the [roadmap](ROADMAP.md), [architecture](docs/architecture.md), and the tests relevant to the change. Use checked-in evidence to recover work if no task log is supplied. Do not locate or open another user's ventures, history or credentials.
2. Start with `src/aifactory/cli.py` and `projects.py` for sessions, `profiles.py` and `adapters/` for provider routing, `company.py`, `organization.py`, `venture.py` and `local_workflow.py` for departments and orchestration. The [provider guide](docs/providers.md) distinguishes Director and employee credentials.
3. For HR and skills see `hr.py`, `project_skills.py`, `skill_acquisition.py`, and [the HR guide](docs/human-resources.md). `mcp_server.py` exposes the project-bound tools; `floor.py` records observed runtime events. Keep `quality.py`, `product_build.py` and `quality_report.py` separate from the founder's approval. `checkpoints.py` and `authorization.py` bind provenance; never substitute a file's contents for founder consent or replay uncertain work.
4. Check `aifactory --help` and use `python3 -B scripts/run_tests.py` for the installed source-tree test suite (see [releasing](docs/releasing.md)). Use disposable installation and run directories and separate fixture results, real provider calls, and product acceptance. Build release artifacts only when authorized; never publish, push, or include local configuration, private projects, session files or credentials.

## Codex and other Director hosts

Follow the same project and approval rules. Codex maintenance uses this guide; a venture session uses only its own instructions and bound MCP. Native Codex authentication does not confer authority to use an API key, another provider or another project. Never copy auth files or weaken isolation. If a capability is unavailable, state what is missing instead of quietly substituting another host or employee provider.
