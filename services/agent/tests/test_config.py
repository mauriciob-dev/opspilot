import pytest
from pydantic import ValidationError

from opspilot_agent.config import Settings

DATABASE_URL = "postgres://u:secret@localhost:5442/opspilot"


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("NODE_ENV", raising=False)


def test_reads_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", DATABASE_URL)
    monkeypatch.setenv("NODE_ENV", "test")

    settings = Settings()  # type: ignore[call-arg]

    assert settings.environment == "test"
    assert settings.database_url.hosts()[0]["port"] == 5442


def test_defaults_environment_to_development(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", DATABASE_URL)

    assert Settings().environment == "development"  # type: ignore[call-arg]


def test_fails_without_database_url() -> None:
    with pytest.raises(ValidationError, match="DATABASE_URL"):
        Settings()  # type: ignore[call-arg]


def test_rejects_non_postgres_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "mysql://u:p@localhost/db")

    with pytest.raises(ValidationError, match="DATABASE_URL"):
        Settings()  # type: ignore[call-arg]


def test_repr_does_not_leak_password(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", DATABASE_URL)

    assert "secret" not in repr(Settings())  # type: ignore[call-arg]
