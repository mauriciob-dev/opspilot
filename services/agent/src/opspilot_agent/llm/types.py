"""Provider-neutral conversation types, shaped like the Bedrock Converse API (ADR 0002).

All models are frozen: a request or response is a value, never mutated after it is
built. That matters later, when an investigation transcript is persisted and hashed.
"""

from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator


class _Value(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class TextBlock(_Value):
    type: Literal["text"] = "text"
    text: str


class ToolUseBlock(_Value):
    """The model asks to call a tool. `id` is echoed back by the matching result."""

    type: Literal["tool_use"] = "tool_use"
    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    input: dict[str, JsonValue]


class ToolResultBlock(_Value):
    """Our answer to a ToolUseBlock. `is_error` lets the model see a tool failed."""

    type: Literal["tool_result"] = "tool_result"
    tool_use_id: str = Field(min_length=1)
    content: str
    is_error: bool = False


ContentBlock = Annotated[TextBlock | ToolUseBlock | ToolResultBlock, Field(discriminator="type")]

Role = Literal["user", "assistant"]


class Message(_Value):
    role: Role
    content: tuple[ContentBlock, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def _blocks_match_role(self) -> Self:
        # Only the model requests tools; only we return their results.
        for block in self.content:
            if isinstance(block, ToolUseBlock) and self.role != "assistant":
                raise ValueError("tool_use blocks are only valid in assistant messages")
            if isinstance(block, ToolResultBlock) and self.role != "user":
                raise ValueError("tool_result blocks are only valid in user messages")
        return self

    @property
    def text(self) -> str:
        return "".join(b.text for b in self.content if isinstance(b, TextBlock))

    @property
    def tool_uses(self) -> tuple[ToolUseBlock, ...]:
        return tuple(b for b in self.content if isinstance(b, ToolUseBlock))


class ToolSpec(_Value):
    """A tool offered to the model. `input_schema` is a JSON Schema object."""

    # Same constraint Bedrock applies to tool names.
    name: str = Field(pattern=r"^[a-zA-Z0-9_-]{1,64}$")
    description: str = Field(min_length=1)
    input_schema: dict[str, JsonValue]


class LLMRequest(_Value):
    system: str | None = None
    messages: tuple[Message, ...] = Field(min_length=1)
    tools: tuple[ToolSpec, ...] = ()
    # No default on purpose: every call site states its output budget (invariant 7).
    max_tokens: int = Field(gt=0)
    # 0 by default: investigations should be as reproducible as the model allows.
    temperature: float = Field(default=0.0, ge=0.0, le=1.0)

    @model_validator(mode="after")
    def _well_formed_conversation(self) -> Self:
        # Converse rejects conversations that don't start with the user or that
        # repeat a role; failing here gives a clearer error than a provider 400.
        if self.messages[0].role != "user":
            raise ValueError("the conversation must start with a user message")
        for prev, curr in zip(self.messages, self.messages[1:], strict=False):
            if prev.role == curr.role:
                raise ValueError("message roles must alternate between user and assistant")
        names = [t.name for t in self.tools]
        if len(names) != len(set(names)):
            raise ValueError("tool names must be unique")
        return self


StopReason = Literal[
    "end_turn",
    "tool_use",
    "max_tokens",
    "stop_sequence",
    "guardrail_intervened",
    "content_filtered",
]


class TokenUsage(_Value):
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens


class LLMResponse(_Value):
    message: Message
    stop_reason: StopReason
    usage: TokenUsage
    model_id: str = Field(min_length=1)

    @model_validator(mode="after")
    def _consistent(self) -> Self:
        if self.message.role != "assistant":
            raise ValueError("a response message must have the assistant role")
        if self.stop_reason == "tool_use" and not self.message.tool_uses:
            raise ValueError("stop_reason 'tool_use' requires at least one tool_use block")
        return self
