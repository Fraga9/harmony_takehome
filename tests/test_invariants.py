import pytest

from app.adapters.client_a import client_a_to_problem
from app.api.schemas_client_a import ClientARequest
from app.domain.models import Assignment, Schedule
from app.scheduler.cp_sat_solver import solve
from app.validation.invariants import ScheduleValidationError, validate_schedule
from tests.fixtures import sample_payload


def test_generated_schedule_satisfies_invariants() -> None:
    problem = client_a_to_problem(ClientARequest.model_validate(sample_payload()))
    result = solve(problem)

    assert result.schedule is not None
    validate_schedule(problem, result.schedule)


def test_validator_catches_precedence_violation() -> None:
    problem = client_a_to_problem(ClientARequest.model_validate(sample_payload()))
    result = solve(problem)
    assert result.schedule is not None

    assignments = list(result.schedule.assignments)
    first = next(item for item in assignments if item.product_id == "P-100" and item.step_index == 1)
    second = next(item for item in assignments if item.product_id == "P-100" and item.step_index == 2)
    assignments[assignments.index(second)] = Assignment(
        product_id=second.product_id,
        step_index=second.step_index,
        capability=second.capability,
        family=second.family,
        resource_id=second.resource_id,
        start_minute=first.start_minute,
        end_minute=first.start_minute + second.duration_minutes,
    )

    with pytest.raises(ScheduleValidationError, match="precedence|overlapping|calendar"):
        validate_schedule(problem, Schedule(assignments=tuple(assignments)))


def test_validator_catches_resource_overlap() -> None:
    problem = client_a_to_problem(ClientARequest.model_validate(sample_payload()))
    result = solve(problem)
    assert result.schedule is not None

    same_resource = {}
    for assignment in result.schedule.assignments:
        same_resource.setdefault(assignment.resource_id, []).append(assignment)
    resource_assignments = next(items for items in same_resource.values() if len(items) >= 2)
    first, second = resource_assignments[:2]
    assignments = list(result.schedule.assignments)
    assignments[assignments.index(second)] = Assignment(
        product_id=second.product_id,
        step_index=second.step_index,
        capability=second.capability,
        family=second.family,
        resource_id=second.resource_id,
        start_minute=first.start_minute,
        end_minute=first.start_minute + second.duration_minutes,
    )

    with pytest.raises(ScheduleValidationError):
        validate_schedule(problem, Schedule(assignments=tuple(assignments)))
