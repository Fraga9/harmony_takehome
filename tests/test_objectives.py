from fastapi.testclient import TestClient

from app.adapters.client_a import client_a_to_problem
from app.api.schemas_client_a import ClientARequest
from app.main import app
from app.scheduler.cp_sat_solver import solve
from app.validation.invariants import validate_schedule
from tests.fixtures import sample_payload


client = TestClient(app)


def test_min_makespan_objective_returns_a_valid_schedule() -> None:
    payload = sample_payload()
    payload["settings"]["objective_mode"] = "min_makespan"

    problem = client_a_to_problem(ClientARequest.model_validate(payload))
    result = solve(problem)

    assert result.schedule is not None
    # Must still honor every hard constraint; the objective only changes what we optimize.
    validate_schedule(problem, result.schedule)
    assert len(result.schedule.assignments) == len(problem.operations)


def test_min_makespan_is_at_least_as_tight_as_min_tardiness() -> None:
    base = sample_payload()

    tardiness_problem = client_a_to_problem(ClientARequest.model_validate({**base, "settings": {**base["settings"], "objective_mode": "min_tardiness"}}))
    makespan_problem = client_a_to_problem(ClientARequest.model_validate({**base, "settings": {**base["settings"], "objective_mode": "min_makespan"}}))

    tardiness_schedule = solve(tardiness_problem).schedule
    makespan_schedule = solve(makespan_problem).schedule
    assert tardiness_schedule is not None and makespan_schedule is not None

    def makespan(schedule) -> int:
        ends = [a.end_minute for a in schedule.assignments]
        starts = [a.start_minute for a in schedule.assignments]
        return max(ends) - min(starts)

    # Optimizing makespan directly cannot produce a worse makespan than optimizing tardiness.
    assert makespan(makespan_schedule) <= makespan(tardiness_schedule)


def test_unsupported_objective_is_rejected_with_structured_error() -> None:
    payload = sample_payload()
    payload["settings"]["objective_mode"] = "min_energy"

    response = client.post("/schedule", json=payload)

    assert response.status_code == 409
    body = response.json()
    assert body["error"] == "infeasible"
    assert any("Unsupported objective_mode" in reason for reason in body["why"])
