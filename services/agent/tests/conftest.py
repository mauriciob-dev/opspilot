import pytest


# Async tests use anyio's pytest plugin (anyio ships with FastAPI): no extra dependency.
@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"
