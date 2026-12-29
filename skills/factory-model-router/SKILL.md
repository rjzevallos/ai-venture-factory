---
name: factory-model-router
description: Decide which AI model does each kind of work - directing, writing, reviewing, judging, routine drafts - by required quality, cost, context, vision, privacy and availability, with a fallback that never repeats uncertain work. Use to configure providers (Claude Code, Anthropic, OpenAI, OpenAI-compatible servers, Ollama), to reduce consumption, to work with local models, or when a provider reaches its limit.
license: Apache-2.0
metadata:
  author: rjzevallos
  version: "1.0.0"
---

# Model router

Choose by role, not by fashion. The model that judges matters more than the one that writes the third draft.

## Inputs

- The kinds of work, how much of each, and what an error costs.
- What the person has: a Claude subscription, API keys, a local server. What data may leave the machine.

## Steps

With the runtime, start with `aifactory providers --recommend`: it looks at the accounts and local servers of this person and proposes who
does what. Explain it in their language and, if they agree, run it again with `--apply`. Without the runtime, ask which accounts they have
(never for a key) and start from this table:

| The person has | Directs and judges | Writes drafts | Programs | If the programmer fails |
| --- | --- | --- | --- | --- |
| only Claude | Claude Opus | Claude Opus | Claude Opus | wait |
| Claude and an OpenAI API key | Claude Opus | GPT Sol | GPT Sol | wait |
| Claude and a local model of 7B or more, such as a Qwen for code | Claude Opus | Claude Opus | the local model | Claude Opus |
| Claude, OpenAI and a local model | Claude Opus | GPT Sol | the local model | GPT Sol |
| no Claude | with the runtime, Claude Code or an Anthropic API key is needed first | - | - | - |

A ChatGPT subscription does not include API use, so it cannot pay for the employees of the runtime. Then refine it:

1. **List the roles.** Director (decides and talks to the person), head (reviews a department), worker (drafts and documents), coder (programs; without one, the worker does it), evaluator
   (judges, should see pictures), fallback.
2. **Needs of each**: context, vision, code quality, language, privacy, speed.
3. **Assign** with [references/roles.md](references/roles.md). The table is a starting point: compare the same five real
   tasks before you trust a cheaper model with important work.
4. **Fallback.** Use it only when the first provider certainly did not do the work: wrong key, no quota, model not found, server off. After
   a timeout or an unclear answer the work may exist and may have been charged: stop and look.
5. **Limits** before starting: tokens and generations per project, and how many at the same time.
6. **Keys** live in the environment. The configuration holds the name of the variable, never its value.

## Output

A table with role, provider and model, why, and what it does when it fails; plus the configuration if the runtime is used.

## Without the runtime

You cannot switch providers or enforce limits from a skill. If your agent lets sub-agents use another model, set it there; otherwise the
result is the table, as advice, and you say so.

## With the runtime

`~/.config/ai-venture-factory/config.toml`:

```toml
profile = "mixed"

[profiles.mixed]
director = "claude-cli:claude-opus-5-6"   # the session itself: Claude Code
worker = "openai:gpt-6.2-sol"
coder = "local:qwen4-coder"               # optional: writes the programs
evaluator = "claude-cli:claude-opus-5-6"
fallback = "openai:gpt-6.2-sol"

[providers.local]
type = "openai-compatible"
base_url = "http://127.0.0.1:1234/v1"
context = 32768

[limits]
tokens_per_project = 2000000
concurrency = 2
```

`aifactory providers` shows it with the keys that are missing. `aifactory providers --test mixed` makes one tiny real request per role.
`aifactory profile <project> mixed` changes one project; accepted work stays.

The Director always works in Claude Code, with its own login, an Anthropic API key, or a gateway that speaks the Anthropic API. The
other roles accept any of the providers.

## Acceptance criteria

- The evaluator is not the same employee as the author, and preferably not the same model.
- No key in a file, a message or a log.
- Every report says which model did each part, also when the fallback worked.
- Terms of use are respected: no shared accounts and no tricks to avoid a limit.

## Example

"I have a Claude subscription and a PC with a small local model." Director and evaluator: Claude. First drafts of texts and tables: local,
without cost and private. Code of the visible part: Claude, because the local model failed 3 of 5 comparisons. Fallback: none. When
the subscription reaches its limit, the project waits and continues later.
