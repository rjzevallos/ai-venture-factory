---
name: ponytail
description: Use for coding, review, maintenance, and refactoring. Make the smallest complete change without cutting safeguards.
license: MIT
metadata:
  version: "c01848810e995f356b91dfcf5d1d24fa8c5dda67"
---

# Ponytail (full)

For coding, review, maintenance and refactoring: trace the affected flow first. Make the smallest complete change: reuse project code, then platform features and existing dependencies. Avoid speculative features or abstractions. Update affected callers and tests. Preserve validation, error handling, security, accessibility, required checks and founder approvals. Report unchecked work and material risk in the final report.

## Inputs

The task, affected implementation, tests, and existing project conventions.

## Output

The smallest readable change that meets the task, with evidence of required checks.

## Acceptance criteria

Scope and permission boundaries remain unchanged. Necessary tests still run. Output schemas and required formats take priority over the style of the final report.

## Example

Reuse a local input component before building a new one; keep its validation and test the changed behavior.

Adapted from [Ponytail](https://github.com/dietrichgebert/ponytail/tree/c01848810e995f356b91dfcf5d1d24fa8c5dda67), MIT, [LICENSE](LICENSE). Factory uses instruction-only mode, without the upstream installer or hooks.
