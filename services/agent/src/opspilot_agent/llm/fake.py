"""Deterministic LLMClient for tests and offline demos: replays a script, no network."""

from collections import deque
from collections.abc import Iterable

from pydantic import JsonValue

from opspilot_agent.llm.errors import LLMError
from opspilot_agent.llm.types import (
    LLMRequest,
    LLMResponse,
    Message,
    TextBlock,
    TokenUsage,
    ToolUseBlock,
)

FAKE_MODEL_ID = "fake-llm"
_DEFAULT_USAGE = TokenUsage(input_tokens=10, output_tokens=5)

type ScriptStep = LLMResponse | LLMError


class ScriptExhaustedError(RuntimeError):
    """The code under test made more model calls than the script anticipated.

    Deliberately not an LLMError: it signals a broken test or a runaway loop, and
    must not be caught by the agent's provider-error handling.
    """


class ScriptedLLMClient:
    """Returns (or raises) the scripted steps in order and records every request.

    It does not check that scripted tool calls name tools offered in the request:
    real models occasionally hallucinate tool names, and tests need to script that.
    """

    def __init__(self, script: Iterable[ScriptStep]) -> None:
        self._script = deque(script)
        self.requests: list[LLMRequest] = []

    @property
    def remaining(self) -> int:
        return len(self._script)

    async def complete(self, request: LLMRequest) -> LLMResponse:
        self.requests.append(request)
        if not self._script:
            raise ScriptExhaustedError(f"no scripted step for model call #{len(self.requests)}")
        step = self._script.popleft()
        if isinstance(step, LLMError):
            raise step
        return step


def text_reply(text: str, *, usage: TokenUsage = _DEFAULT_USAGE) -> LLMResponse:
    return LLMResponse(
        message=Message(role="assistant", content=(TextBlock(text=text),)),
        stop_reason="end_turn",
        usage=usage,
        model_id=FAKE_MODEL_ID,
    )


def tool_call(
    name: str,
    tool_input: dict[str, JsonValue],
    *,
    call_id: str | None = None,
    usage: TokenUsage = _DEFAULT_USAGE,
) -> LLMResponse:
    block = ToolUseBlock(id=call_id or f"call_{name}", name=name, input=tool_input)
    return LLMResponse(
        message=Message(role="assistant", content=(block,)),
        stop_reason="tool_use",
        usage=usage,
        model_id=FAKE_MODEL_ID,
    )
