import pytest

from opspilot_agent.llm.errors import (
    LLMContextLengthError,
    LLMError,
    LLMInvalidRequestError,
    LLMThrottledError,
    LLMUnavailableError,
)


@pytest.mark.parametrize(
    ("error", "retryable"),
    [
        (LLMThrottledError, True),
        (LLMUnavailableError, True),
        (LLMContextLengthError, False),
        (LLMInvalidRequestError, False),
    ],
)
def test_retryability(error: type[LLMError], retryable: bool) -> None:
    assert issubclass(error, LLMError)
    assert error("boom").retryable is retryable
