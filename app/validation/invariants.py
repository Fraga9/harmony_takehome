from app.domain.models import Assignment, Schedule, SchedulingProblem


class ScheduleValidationError(ValueError):
    pass


def validate_schedule(problem: SchedulingProblem, schedule: Schedule) -> None:
    operations = problem.operation_by_key()
    assignments = {assignment.operation_key: assignment for assignment in schedule.assignments}
    if set(assignments) != set(operations):
        raise ScheduleValidationError("Schedule does not contain exactly one assignment for each operation")

    resources = {resource.id: resource for resource in problem.resources}
    for assignment in schedule.assignments:
        operation = operations[assignment.operation_key]
        resource = resources.get(assignment.resource_id)
        if resource is None:
            raise ScheduleValidationError(f"Unknown resource {assignment.resource_id}")
        if operation.capability not in resource.capabilities:
            raise ScheduleValidationError(f"Resource {resource.id} cannot run capability {operation.capability}")
        if assignment.duration_minutes != operation.duration_minutes:
            raise ScheduleValidationError(f"Assignment {assignment.operation_key} has invalid duration")
        if assignment.start_minute < 0 or assignment.end_minute > problem.horizon_minutes:
            raise ScheduleValidationError(f"Assignment {assignment.operation_key} is outside horizon")
        if not any(
            assignment.start_minute >= max(0, window.start_minute)
            and assignment.end_minute <= min(problem.horizon_minutes, window.end_minute)
            for window in resource.calendar
        ):
            raise ScheduleValidationError(f"Assignment {assignment.operation_key} does not fit a resource calendar window")

    for job in problem.jobs:
        for previous, current in zip(job.operations, job.operations[1:]):
            if assignments[current.key].start_minute < assignments[previous.key].end_minute:
                raise ScheduleValidationError(f"Job {job.id} violates route precedence")

    for resource in problem.resources:
        resource_assignments = sorted(
            [assignment for assignment in schedule.assignments if assignment.resource_id == resource.id],
            key=lambda item: (item.start_minute, item.end_minute, item.product_id, item.step_index),
        )
        _validate_resource_sequence(problem, resource_assignments)


def _validate_resource_sequence(problem: SchedulingProblem, assignments: list[Assignment]) -> None:
    for previous, current in zip(assignments, assignments[1:]):
        setup = problem.changeover_minutes.get((previous.family, current.family), 0)
        required_start = previous.end_minute + setup
        if current.start_minute < required_start:
            if setup:
                raise ScheduleValidationError(
                    f"Resource {current.resource_id} violates changeover {previous.family}->{current.family}"
                )
            raise ScheduleValidationError(f"Resource {current.resource_id} has overlapping assignments")
