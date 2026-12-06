from typing import Protocol

from opspilot_agent.llm.types import LLMRequest, LLMResponse


class LLMClient(Protocol):
    """The only way the agent reaches a model (CLAUDE.md invariant 4, ADR 0002).

    A Protocol, not an ABC: adapters satisfy it structurally and mypy checks them
    at every call site, without an inheritance dependency on this module.
    """

    async def complete(self, request: LLMRequest) -> LLMResponse:
        """Run one model turn.

        Raises only `LLMError` subclasses; provider exceptions must not escape.
        """
        ...
