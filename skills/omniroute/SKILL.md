---
name: omniroute
description: Use offline to qualify an optional fixed-route OmniRoute installation before considering explicit activation.
license: MIT
metadata:
  version: "5872f8b33e16f835b4b333595404c2b383ae46a9"
---

# OmniRoute readiness

Factory does not install, start or activate this gateway. Codex remains native and Strata remains the selected worker wherever already configured. The existing `openai-compatible` adapter can send the request format, but does not expose authenticated upstream routing receipts today. A match of the wire check is needed before selecting it as a provider, and it is not enough: the owner decides.

## Inputs

The owner installs and starts the gateway, never the Factory, in a folder of its own. By default it listens on every network of the machine and asks for no key, so `OMNIROUTE_SERVER_HOST` is not optional (`capture_receipt.py` refuses a gateway that others can reach):

```bash
npm init -y && npm install --ignore-scripts omniroute@3.8.56
export DATA_DIR="$PWD/data" OMNIROUTE_SERVER_HOST=127.0.0.1
npx omniroute setup --non-interactive --password "$OMNIROUTE_PASSWORD" --add-provider --provider openai --api-key synthetic --default-model gpt-synthetic --provider-base-url http://127.0.0.1:9901/v1
npx omniroute serve --headless --no-open --no-tray
```

That is one connection, to the port where `capture_receipt.py` plays the part of the upstream. Compression is off by default. In another terminal:

```bash
python3 scripts/capture_receipt.py openai/gpt-synthetic > packet.json
python3 scripts/check_receipt.py < packet.json
```

The packet is an isolated **synthetic** capture containing `expected_provider`, `expected_model`, response `headers`, `sent_messages`, and `upstream_messages`. No credentials or private content.

## Output

`scripts/check_receipt.py` reads a bounded JSON fixture from stdin. It returns the reported effective provider and model only when the pinned gateway version, single route, no fallback/cache hit, passthrough policy and intact messages match. A match never activates the gateway or verifies a live deployment.

## Acceptance criteria

Before any activation, approve and verify exactly one direct non-billed upstream, no combo or hidden fallback, and disable compression, prompt/tool mutation, semantic caching and payload logging. Require authoritative upstream attribution and test every protected input span against what the upstream received. Keep contract text, requirements, code, tests and evidence whole. Replace repeated reads with scoped retrieval; do not use semantic pruning or summarized test outputs to save tokens.

## Use after a match

Stop the gateway, choose a new `DATA_DIR` and repeat `setup` with the address, key and model of the real upstream, one that the owner has authorised. Then add the gateway to the configuration as one more compatible server:

```toml
[providers.omniroute]
type = "openai-compatible"
base_url = "http://127.0.0.1:20128/v1"
context = 8192

[profiles.omniroute]
director = "claude-cli:claude-opus-5-6"
worker = "omniroute:PROVIDER/MODEL"
evaluator = "claude-cli:claude-opus-5-6"
```

`aifactory providers --test omniroute` sends one tiny request, and `aifactory profile PROJECT omniroute` uses it in one project. The Factory does not read the receipts of real work, so capture a new one after every change of the gateway. A small model may be refused because its drafts do not have the required format.

## Example

A synthetic fixture shows a single route, then a second fixture reports a fallback or dropped test log. The second fixture must fail closed even if the answer appears useful.

[OmniRoute 3.8.56](https://github.com/cheaper-inference/omniroute/tree/5872f8b33e16f835b4b333595404c2b383ae46a9), [LICENSE](LICENSE). The Node service, SQLite databases, native packages and its installers are not Factory dependencies.
