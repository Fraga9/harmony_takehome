from app.adapters.client_a import client_a_to_problem
from app.api.schemas_client_a import ClientARequest
from app.kpis.calculator import calculate_kpis
from app.scheduler.cp_sat_solver import solve
from tests.fixtures import kpi_payload


def test_kpis_are_reproducible_for_controlled_case() -> None:
    problem = client_a_to_problem(ClientARequest.model_validate(kpi_payload()))
    result = solve(problem)

    assert result.schedule is not None
    kpis = calculate_kpis(problem, result.schedule)

    assert kpis.tardiness_minutes == 10
    assert kpis.changeover_count == 1
    assert kpis.changeover_minutes == 10
    assert kpis.makespan_minutes == 60
    assert kpis.utilization_pct == {"Line-1": 42}
