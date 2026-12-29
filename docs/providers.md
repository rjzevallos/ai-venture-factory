# Providers and models

Every role can use a different model. The configuration is `~/.config/ai-venture-factory/config.toml`, and projects cannot change it.

| Role | What it does | If you leave it out |
| --- | --- | --- |
| `director` | talks to you, researches, designs the organisation | required |
| `worker` | writes drafts, documents, data and drawings | required |
| `coder` | writes the programs: pages, services, modules, tests, games and parametric models | the worker does it |
| `evaluator` | judges samples and products; it should see pictures | the worker's model, always as another employee |
| `head` | reviews the drafts of their department | no review by heads |
| `fallback` | writes when the worker or the coder certainly did not; it never stands in for the evaluator or a head | the task waits |

## The built-in profile

`opus`: Director and employees with Claude Opus 5.6 through your own Claude Code. There is nothing to configure.

`local` is an example of the opposite: a Director through your own gateway and employees on a local Strata server.

## What suits your accounts

```bash
aifactory providers --recommend            # looks and proposes; changes nothing
aifactory providers --recommend --apply    # writes it for new projects and keeps the earlier file
```

The installation shows it too, and asks. It looks whether Claude Code is signed in, whether `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` exist (never their
value), and which models Ollama, LM Studio or the servers of your configuration offer. Claude directs and judges, GPT writes the drafts if you
have its API key, and a local model of 7B or more programs. Small contexts write small files: 65,536 tokens or more give the full size of each type.

## Your own profile

```toml
profile = "mixed"

[profiles.mixed]
director = "claude-cli:claude-opus-5-6"
worker = "openai:gpt-6.2-sol"
coder = "lmstudio:qwen4-coder"
evaluator = "claude-cli:claude-opus-5-6"
fallback = "openai:gpt-6.2-sol"

[providers.lmstudio]
type = "openai-compatible"
base_url = "http://127.0.0.1:1234/v1"
context = 32768

[limits]
tokens_per_project = 2000000
generations_per_project = 300
concurrency = 2
```

```bash
aifactory providers                    # profiles, missing keys and limits
aifactory providers --test mixed       # one tiny real request per role
aifactory profile <project> mixed      # change one project; accepted work is kept
```

## Types

| `type` | For | Key |
| --- | --- | --- |
| `claude-cli` | your Claude Code and its subscription | your login, nothing to write |
| `anthropic` | Anthropic API | `ANTHROPIC_API_KEY` |
| `openai` | OpenAI API | `OPENAI_API_KEY` |
| `openai-compatible` | LM Studio, vLLM, LiteLLM, llama.cpp and other servers; needs `base_url` | only if you set `api_key_env` |
| `ollama` | Ollama on this machine | none |

A provider accepts `base_url`, `api_key_env` (the **name** of the variable), `context` (tokens), `output` (tokens), `vision` and `timeout`
(seconds). An address outside this machine or a private network must use HTTPS. A server of yours receives one request at a time; `shared = false` allows more.

Strata, a local server for one Qwen model, has its own type of worker (`strata-local`) with a small context; the factory gives it
smaller tasks.

## What was tested

| Provider | How |
| --- | --- |
| Claude Code with Claude Opus 5.6 | real work, see [the acceptance results](results.md) |
| Anthropic API, OpenAI API, compatible servers, Ollama | the requests, errors, limits and fallback against a local server that plays their part. **Not tested with their real services in this version** |

## The Director

The existing Claude Code Director can use `claude-cli` (your login), `anthropic` (your API key) or `gateway`, a server that speaks the Anthropic API at `ANTHROPIC_BASE_URL`. Its profile and defaults are unchanged.

The opt-in `codex` profile connects the native Codex Director to the same project-scoped Python MCP, with Qwen4 Swift through Strata as its employee provider and no fallback. It is not an OpenAI API connection or a Codex employee adapter. `aifactory new --profile codex --no-start "Synthetic idea"` prepares a project without starting either client. For a live session, the operator must supply a dedicated personal `AIFACTORY_CODEX_HOME` and an explicitly verified `AIFACTORY_CODEX_RUNNER`; `AIFACTORY_CODEX_BIN` is an optional absolute path to the native binary. The runner receives the native binary and its arguments, with the project as its working directory. It must enforce filesystem and network isolation for this installation, and may not disclose credential files to tools or other projects. A standard read-only Codex tool policy by itself does not prove that isolation. Do not copy auth files or reuse unrelated sessions.

In the first Codex mode the Director can coordinate workflows and inspect local HR, skills and recorded Quality. Remote skill acquisition and founder decisions remain outside the session. Agent Floor records observed requests at the shared MCP boundary; it does not synthesize Codex UI events. Live Codex plus Swift acceptance must be established separately from local tests.

## What happens when something fails

- **It certainly did not answer** (wrong key, no quota, unknown model, server off): the fallback answers if there is one; if not, the task
  is paused and continues later.
- **Nobody knows** (time ran out, connection lost, server error): the task stops. It is not sent again, because it may exist and may have
  been charged.
- **Limit reached**: the project stops with `budget-exhausted`. Change the limit to continue.

Every receipt records which model really did the work.

Use each service under its terms. The factory does not share accounts and has no mechanism to avoid their limits.

## Optional OmniRoute (not enabled)

The same OpenAI-compatible request contract is compatible with a single OmniRoute chat endpoint. A generic configured model name does not prove which upstream actually handled a request. Before enabling it, follow the [OmniRoute skill](../skills/omniroute/SKILL.md) with a synthetic wire fixture, verify the gateway profile has no fallback, caching, compression or paid path, and arrange authoritative effective-provider/model receipts. Do not use `auto` or switch an existing Codex or Strata profile.
