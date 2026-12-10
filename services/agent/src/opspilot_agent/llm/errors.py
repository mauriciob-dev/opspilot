"""Domain errors every LLMClient adapter maps provider failures into.

The agent loop branches on these types (retry, shrink context, give up) and never
sees botocore or any other provider exception.
"""

from typing import ClassVar


class LLMError(Exception):
    """Base for model-access failures. `retryable` tells the caller whether backing
    off and sending the same request again can succeed."""

    retryable: ClassVar[bool] = False


class LLMThrottledError(LLMError):
    """Rate or quota limit hit (Bedrock ThrottlingException)."""

    retryable = True


class LLMUnavailableError(LLMError):
    """Transient provider-side failure: 5xx, model not ready, timeout."""

    retryable = True


class LLMContextLengthError(LLMError):
    """The request exceeds the model's context window. Retrying the same request
    is pointless; the caller must drop or summarize history first."""


class LLMInvalidRequestError(LLMError):
    """The provider rejected the request as malformed. A bug on our side."""
