import pytest

from opspilot_agent.llm.errors import LLMThrottledError
from opspilot_agent.llm.fake import (
    FAKE_MODEL_ID,
    ScriptedLLMClient,
    ScriptExhaustedError,
    text_reply,
    tool_call,
)
from opspilot_agent.llm.port import LLMClient
from opspilot_agent.llm.types import LLMRequest, Message, TextBlock

pytestmark = pytest.mark.anyio

REQUEST = LLMRequest(
    messages=(Message(role="user", content=(TextBlock(text="hi"),)),), max_tokens=256
)


async def test_replays_script_in_order_and_records_requests() -> None:
    client = ScriptedLLMClient([tool_call("get_metrics", {"metric": "CPU"}), text_reply("done")])

    first = await client.complete(REQUEST)
    second = await client.complete(REQUEST)

    assert first.message.tool_uses[0].name == "get_metrics"
    assert second.message.text == "done"
    assert client.requests == [REQUEST, REQUEST]
    assert client.remaining == 0


async def test_raises_scripted_errors() -> None:
    client = ScriptedLLMClient([LLMThrottledError("slow down"), text_reply("ok")])

    with pytest.raises(LLMThrottledError):
        await client.complete(REQUEST)
    assert (await client.complete(REQUEST)).message.text == "ok"


async def test_fails_loudly_when_script_runs_out() -> None:
    client = ScriptedLLMClient([])

    with pytest.raises(ScriptExhaustedError, match="#1"):
        await client.complete(REQUEST)
    assert client.requests == [REQUEST]


def test_helpers_build_valid_responses() -> None:
    reply = tool_call("get_logs", {"group": "/app"}, call_id="abc")

    assert reply.stop_reason == "tool_use"
    assert reply.message.tool_uses[0].id == "abc"
    assert reply.model_id == FAKE_MODEL_ID
    assert text_reply("x").stop_reason == "end_turn"


def test_satisfies_the_port() -> None:
    # Static check: mypy fails this assignment if the fake drifts from the Protocol.
    client: LLMClient = ScriptedLLMClient([])
    assert client is not None
