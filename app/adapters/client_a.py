from datetime import datetime

from app.api.schemas_client_a import ClientARequest
from app.domain.models import Job, Operation, Resource, SchedulingProblem, WorkWindow


def _minutes_from(start: datetime, value: datetime) -> int:
    return int((value - start).total_seconds() // 60)


def _parse_changeover_key(key: str) -> tuple[str, str]:
    parts = key.split("->", 1)
    if len(parts) != 2:
        raise ValueError(f"Invalid changeover key: {key}")
    return parts[0], parts[1]


def client_a_to_problem(request: ClientARequest) -> SchedulingProblem:
    horizon_start = request.horizon.start
    horizon_minutes = _minutes_from(horizon_start, request.horizon.end)

    resources = []
    for resource in request.resources:
        windows = []
        for start, end in resource.calendar:
            start_minute = max(0, _minutes_from(horizon_start, start))
            end_minute = min(horizon_minutes, _minutes_from(horizon_start, end))
            windows.append(WorkWindow(start_minute=start_minute, end_minute=end_minute))
        resources.append(Resource(id=resource.id, capabilities=frozenset(resource.capabilities), calendar=tuple(windows)))

    jobs = []
    for product in request.products:
        operations = []
        for index, step in enumerate(product.route, start=1):
            operations.append(
                Operation(
                    product_id=product.id,
                    step_index=index,
                    capability=step.capability,
                    duration_minutes=step.duration_minutes,
                    family=product.family,
                )
            )
        jobs.append(
            Job(
                id=product.id,
                family=product.family,
                due_minute=_minutes_from(horizon_start, product.due),
                operations=tuple(operations),
            )
        )

    changeovers = {
        _parse_changeover_key(key): minutes for key, minutes in request.changeover_matrix_minutes.values.items()
    }

    return SchedulingProblem(
        horizon_start=horizon_start,
        horizon_end=request.horizon.end,
        horizon_minutes=horizon_minutes,
        resources=tuple(resources),
        jobs=tuple(jobs),
        changeover_minutes=changeovers,
        objective_mode=request.settings.objective_mode,
        time_limit_seconds=request.settings.time_limit_seconds,
    )
