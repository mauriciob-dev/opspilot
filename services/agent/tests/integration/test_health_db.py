from fastapi.testclient import TestClient

from opspilot_agent.app import create_app


# Runs against the compose Postgres; requires DATABASE_URL (make test loads .env).
def test_health_against_real_database() -> None:
    with TestClient(create_app()) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "db": "up"}
