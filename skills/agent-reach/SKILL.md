---
name: agent-reach
description: Use for optional public research evidence from an explicitly authorized Agent Reach channel when Exa is insufficient.
license: MIT
metadata:
  version: "af15a76c4a1debb6246e5d99cef1af0535bd56e3"
---

# Agent Reach evidence

Exa is the primary search tool. Startup, Marketing, Human Resources and Software may use public GitHub evidence as a supplement. The current integration only **imports** a result supplied by the operator. Factory does not install or run the Agent Reach backend, and does not verify the retrieval itself.

## Inputs

An explicitly public repository, issue or pull request; a verbatim excerpt; the pinned revision; and an operator configuration `[research]` with `agent_reach_channels = ["github"]`. No channels are on by default.

## Output

An existing venture evidence record (`aifactory run PROJECT venture evidence VENTURE`). Use a JSON payload with `provider: "agent-reach"`, `channel: "github"`, `revision: "af15a76c4a1debb6246e5d99cef1af0535bd56e3"`, the original query, and `sources` containing `url`, `title` and `excerpt`.

## Acceptance criteria

No hosted or paid services, credentials, personal cookies, browser sessions, auto-setup, or fallback backends. URLs with userinfo, query strings or fragments and non-GitHub sources are rejected. Keep source identity, timestamp of import, excerpt checksum, and `imported-unverified` provenance. Independently validate a material claim against its source; do not infer authenticity from the revision field.

## Example

Import a short public issue excerpt after Exa finds the repository, and cite the resulting evidence ID in the plan. If the read would require login, use only a separately authorized public source.

[Upstream Agent Reach 1.6.3](https://github.com/Panniantong/Agent-Reach/tree/af15a76c4a1debb6246e5d99cef1af0535bd56e3), [LICENSE](LICENSE). The upstream installer activates channels and can interact with browser state; do not run it as part of Factory setup. Its optional Python stack includes Requests, Loguru, PyYAML and yt-dlp; none is added to Factory.
