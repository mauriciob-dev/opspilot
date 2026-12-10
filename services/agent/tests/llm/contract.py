"""Behaviour every LLMClient adapter must show, whatever provider sits behind it.

Usage: subclass `LLMClientContract` in a `Test*` class and implement the factories.
Each factory returns a client primed to answer the next `complete()` call in one way:
the fake via its script, the Bedrock adapter (later) via botocore's Stubber.
"""

from abc import ABC, abstractmethod

import pytest
from pydantic import JsonValue

from opspilot_agent.llm.errors import LLMError, LLMThrottledError
from opspilot_agent.llm.port import LLMClient
from opspilot_agent.llm.types import LLMRequest, Message, TextBlock, ToolSpec

TOOL = ToolSpec(
    name="get_metrics",
    description="Read a CloudWatch metric",
    input_schema={"type": "object", "properties": {"metric": {"type": "string"}}},
)
REQUEST = LLMRequest(
    system="You investigate alarms.",
    messages=(Message(role="user", content=(TextBlock(text="CPU alarm on web-1"),)),),
    tools=(TOOL,),
    max_tokens=256,
)


class LLMClientContract(ABC):
    @abstractmethod
    def client_replying_text(self, text: str) -> LLMClient: ...

    @abstractmethod
    def client_calling_tool(self, name: str, tool_input: dict[str, JsonValue]) -> LLMClient: ...

    @abstractmethod
    def client_throttled(self) -> LLMClient: ...

    @pytest.mark.anyio
    async def test_text_reply_ends_the_turn(self) -> None:
        response = await self.client_replying_text("Root cause: deploy at 10:02").complete(REQUEST)

        assert response.stop_reason == "end_turn"
        assert response.message.role == "assistant"
        assert response.message.text == "Root cause: deploy at 10:02"
        assert response.message.tool_uses == ()

    @pytest.mark.anyio
    async def test_tool_call_is_answerable(self) -> None:
        client = self.client_calling_tool("get_metrics", {"metric": "CPUUtilization"})

        response = await client.complete(REQUEST)

        assert response.stop_reason == "tool_use"
        (call,) = response.message.tool_uses
        assert call.name == "get_metrics"
        assert call.input == {"metric": "CPUUtilization"}
        assert call.id  # needed to send the ToolResultBlock back

    @pytest.mark.anyio
    async def test_reports_usage_and_model(self) -> None:
        response = await self.client_replying_text("ok").complete(REQUEST)

        assert response.usage.input_tokens > 0
        assert response.usage.output_tokens > 0
        assert response.model_id

    @pytest.mark.anyio
    async def test_provider_throttling_surfaces_as_domain_error(self) -> None:
        with pytest.raises(LLMThrottledError) as excinfo:
            await self.client_throttled().complete(REQUEST)

        assert isinstance(excinfo.value, LLMError)
        assert excinfo.value.retryable
