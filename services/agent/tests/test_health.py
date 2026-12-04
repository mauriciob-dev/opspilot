from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import PostgresDsn

from opspilot_agent.app import create_app, get_db
from opspilot_agent.config import Settings
from opspilot_agent.db import DatabaseUnavailableError


class FakeDatabase:
    def __init__(self, error: Exception | None = None) -> None:
        self._error = error

    async def ping(self) -> None:
        if self._error:
            raise self._error


def app_with(db: FakeDatabase) -> FastAPI:
    settings = Settings(database_url=PostgresDsn("postgres://u:p@localhost/x"))
    app = create_app(settings)
    app.dependency_overrides[get_db] = lambda: db
    return app


# TestClient is used without `with`, so the lifespan (real pool) never runs.
def test_health_ok() -> None:
    response = TestClient(app_with(FakeDatabase())).get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": "up"}


def test_health_503_when_db_down() -> None:
    db = FakeDatabase(DatabaseUnavailableError("connection refused"))
    response = TestClient(app_with(db)).get("/health")

    assert response.status_code == 503
    assert response.json() == {"detail": {"status": "error", "db": "down"}}
