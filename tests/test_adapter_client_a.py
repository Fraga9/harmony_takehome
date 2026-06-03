from app.adapters.client_a import client_a_to_problem
from app.api.schemas_client_a import ClientARequest
from tests.fixtures import sample_payload


def test_client_a_adapter_maps_to_canonical_minutes_and_routes() -> None:
    problem = client_a_to_problem(ClientARequest.model_validate(sample_payload()))

    assert problem.horizon_minutes == 480
    assert len(problem.resources) == 4
    assert len(problem.jobs) == 4
    assert problem.jobs[0].id == "P-100"
    assert problem.jobs[0].due_minute == 270
    assert [operation.step_index for operation in problem.jobs[0].operations] == [1, 2, 3]
    assert problem.jobs[0].operations[0].capability == "fill"
    assert problem.changeover_minutes[("standard", "premium")] == 20
