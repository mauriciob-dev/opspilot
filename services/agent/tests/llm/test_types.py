import pytest
from pydantic import ValidationError

from opspilot_agent.llm.types import (
    LLMRequest,
    LLMResponse,
    Message,
    TextBlock,
    TokenUsage,
    ToolResultBlock,
    ToolSpec,
    ToolUseBlock,
)

USER = Message(role="user", content=(TextBlock(text="Why is CPU high?"),))
TOOL_USE = ToolUseBlock(id="t1", name="get_metrics", input={"metric": "CPUUtilization"})
ASSISTANT = Message(role="assistant", content=(TOOL_USE,))
USAGE = TokenUsage(input_tokens=12, output_tokens=7)


def test_blocks_parse_from_json_by_discriminator() -> None:
    message = Message.model_validate(
        {
            "role": "assistant",
            "content": [
                {"type": "text", "text": "Checking metrics."},
                {"type": "tool_use", "id": "t1", "name": "get_metrics", "input": {"n": 1}},
            ],
        }
    )

    assert message.text == "Checking metrics."
    assert message.tool_uses == (ToolUseBlock(id="t1", name="get_metrics", input={"n": 1}),)
    assert Message.model_validate_json(message.model_dump_json()) == message


def test_values_are_immutable() -> None:
    with pytest.raises(ValidationError):
        USER.role = "assistant"


def test_message_needs_content() -> None:
    with pytest.raises(ValidationError):
        Message(role="user", content=())


def test_only_assistant_requests_tools() -> None:
    with pytest.raises(ValidationError, match="tool_use blocks"):
        Message(role="user", content=(TOOL_USE,))


def test_only_user_returns_tool_results() -> None:
    with pytest.raises(ValidationError, match="tool_result blocks"):
        Message(role="assistant", content=(ToolResultBlock(tool_use_id="t1", content="42"),))


def test_tool_name_follows_provider_constraint() -> None:
    with pytest.raises(ValidationError):
        ToolSpec(name="get metrics", description="x", input_schema={"type": "object"})


def test_request_accepts_a_tool_round_trip() -> None:
    result = Message(role="user", content=(ToolResultBlock(tool_use_id="t1", content="97%"),))

    request = LLMRequest(messages=(USER, ASSISTANT, result), max_tokens=512)

    assert request.temperature == 0.0
    assert request.tools == ()


def test_request_must_start_with_user() -> None:
    with pytest.raises(ValidationError, match="start with a user"):
        LLMRequest(messages=(ASSISTANT,), max_tokens=512)


def test_request_roles_must_alternate() -> None:
    with pytest.raises(ValidationError, match="alternate"):
        LLMRequest(messages=(USER, USER), max_tokens=512)


def test_request_rejects_duplicate_tool_names() -> None:
    tool = ToolSpec(name="get_metrics", description="Read metrics", input_schema={})

    with pytest.raises(ValidationError, match="unique"):
        LLMRequest(messages=(USER,), tools=(tool, tool), max_tokens=512)


def test_request_requires_positive_max_tokens() -> None:
    with pytest.raises(ValidationError):
        LLMRequest(messages=(USER,), max_tokens=0)


def test_response_must_come_from_assistant() -> None:
    with pytest.raises(ValidationError, match="assistant role"):
        LLMResponse(message=USER, stop_reason="end_turn", usage=USAGE, model_id="m")


def test_tool_use_stop_reason_requires_a_tool_use_block() -> None:
    text_only = Message(role="assistant", content=(TextBlock(text="done"),))

    with pytest.raises(ValidationError, match="requires at least one tool_use"):
        LLMResponse(message=text_only, stop_reason="tool_use", usage=USAGE, model_id="m")


def test_usage_total() -> None:
    assert USAGE.total_tokens == 19
