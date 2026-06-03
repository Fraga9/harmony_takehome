from fastapi.testclient import TestClient

from app.main import app
from tests.fixtures import sample_payload


client = TestClient(app)


def test_healthcheck() -> None:
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_post_schedule_returns_assignments_and_kpis() -> None:
    response = client.post("/schedule", json=sample_payload())

    assert response.status_code == 200
    data = response.json()
    assert len(data["assignments"]) == 11
    assert data["kpis"]["tardiness_minutes"] >= 0
    assert set(data["kpis"]["utilization_pct"]) == {"Fill-1", "Fill-2", "Label-1", "Pack-1"}


def test_schedule_is_deterministic() -> None:
    payload = sample_payload()

    first = client.post("/schedule", json=payload)
    second = client.post("/schedule", json=payload)

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json() == second.json()
