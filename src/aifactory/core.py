"""Small contracts shared by the workflow runner and every model provider."""

from dataclasses import dataclass
import re

from .adapters.transport import ProviderResult

RUN_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}\Z')
IN_FLIGHT = 'in-flight'  # name of the marker that says a generation may be running

# The smallest context a worker can have, in tokens. Every task of a plan declares budgets inside it, so a plan stays
# runnable by a small local model; a larger worker declares its own prompt limit and gets the rich texts.
CONTEXT, COMPLETION = 8192, 2048
SYSTEM = 'You produce review-only text. Do not execute code, call tools, edit files, or invent evidence.'
MARGIN = 256 + len(SYSTEM.encode())


class LocalFailure(ValueError):
    """A provider refused or failed; the text is a stable code, never provider output."""

    @property
    def status(self):
        return str(self)


class LargeWorker:
    """Nominal sizes of a worker with a large context, to say whether something fits one when another one is active."""
    file_limit, prompt_limit = 64_000, 300_000  # bytes; the largest type is asked for 40,000 and has room to be corrected


# Nothing was generated: the service refused the request, no process or connection started, or a limit of the user stopped it.
REFUSALS = frozenset({'quota-exhausted', 'login-required', 'claude-unavailable', 'claude-busy', 'provider-unavailable', 'provider-busy',
                      'model-unavailable', 'request-refused', 'key-missing', 'budget-exhausted'})


# The request was sent and nobody knows what was generated. It is never sent again without the owner's own decision.
UNCERTAIN = frozenset({'timeout', 'claude-outcome-uncertain', 'claude-output-incomplete', 'provider-outcome-uncertain', 'terminal-evidence-missing'})


@dataclass(frozen=True)
class Generation(ProviderResult):
    """One answer of a model: `status` is `proposed` or a code. `model` says who answered when a fallback did."""
    metrics: dict | None = None
    model: str | None = None


class InvalidTask(ValueError):
    """Invalid tool arguments; no checkpoint or dispatch is allowed."""


def require_synthetic(workspace, simulated):
    if workspace.scope != 'prototype' or workspace.synthetic is not True or type(simulated) is not bool:
        raise InvalidTask('Authorized synthetic prototype workspace required.')
