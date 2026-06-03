from fastapi.testclient import TestClient

from app.main import app
from tests.fixtures import sample_payload


client = TestClient(app)


def test_infeasible_when_required_capability_has_no_resource() -> None:
    payload = sample_payload()
    payload["resources"] = [resource for resource in payload["resources"] if "label" not in resource["capabilities"]]

    response = client.post("/schedule", json=payload)

    assert response.status_code == 409
    body = response.json()
    assert body["error"] == "infeasible"
    assert any("requires capability label" in reason for reason in body["why"])


def test_infeasible_when_operation_cannot_fit_any_window() -> None:
    payload = sample_payload()
    payload["products"][0]["route"][0]["duration_minutes"] = 600

    response = client.post("/schedule", json=payload)

    assert response.status_code == 409
    body = response.json()
    assert body["error"] == "infeasible"
    assert any("cannot fit" in reason for reason in body["why"])
