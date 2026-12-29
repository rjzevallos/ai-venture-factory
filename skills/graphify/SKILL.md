---
name: graphify
description: Use an optional project-local code graph for repeated architecture, dependency and code-navigation questions.
license: Apache-2.0
metadata:
  version: "93060102f482ff4c757344187fe51b0192bdc3ad"
---

# Graphify in Factory

Use the graph for questions such as "what depends on this?" in code of many files. In a few small files, a text search costs less. Prefer direct source reads for a single lookup, sensitive areas, stale data, and decisions that require primary evidence. Graphify complements Engram: a graph maps code; memory records decisions.

## Inputs

One Factory project and a bounded allowlist of explicitly admitted, non-private source files. A separate local mode-0700 package tree of `graphifyy==0.9.133` is optional and not installed by Factory; the owner can make it with `uv pip install --only-binary :all: --link-mode copy --python /usr/bin/python3 --target ENGINE graphifyy==0.9.133` and `chmod 700 ENGINE`. ENGINE is an absolute path outside the projects folder, and `/usr/bin/python3` has to be 3.11.5 or later. Do not run upstream installers, hooks, global graphs, semantic extraction, or cloud features.

## Output

A private per-project code graph and source anchors. Build or refresh with `aifactory code-graph PROJECT refresh --engine ENGINE --file src/main.py` (repeat `--file`, up to 128 files; paths have letters, digits, `-`, `_` and `.`, without spaces). Ask with `aifactory code-graph PROJECT query --term save_loan`, one exact name of a function, class or file each time: it answers who uses it and what it uses, with file and line, usually in less than 300 tokens and without the engine. With `--engine ENGINE` the engine explores the neighbourhood of a term instead, which costs more and may cut relations. `status` reports missing, current, or stale without running Graphify. Once a snapshot exists, restart the Director to expose `factory_code_graph`, which provides bounded local source anchors without executing the optional engine.

## Acceptance criteria

The engine reads a temporary copy of only the admitted code and cannot use the host network. Exclude credentials, sessions and other projects; never assume a secret scan declassifies a file. Refresh after source edits, additions, or removals. Query output is capped separately from the graph; verify important claims against the source.

## Example

Ask the graph where `Main` calls a service, then open the returned source file to verify the boundary. If the engine is unavailable, read the code directly without silently substituting another service.

Upstream: [Graphify at the pinned revision](https://github.com/Graphify-Labs/graphify/tree/93060102f482ff4c757344187fe51b0192bdc3ad). The Factory integration is covered by [LICENSE](LICENSE). Upstream dependencies and the separate upstream Apache/MIT notices apply only if its engine is provisioned.
