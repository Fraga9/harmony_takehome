from app.domain.models import SchedulingProblem
from app.scheduler.objectives import OBJECTIVES


def diagnose(problem: SchedulingProblem) -> list[str]:
    reasons: list[str] = []
    if problem.objective_mode not in OBJECTIVES:
        supported = ", ".join(sorted(OBJECTIVES))
        reasons.append(f"Unsupported objective_mode: {problem.objective_mode} (supported: {supported})")

    capability_to_resources = {}
    for resource in problem.resources:
        valid_windows = [
            window
            for window in resource.calendar
            if window.end_minute > window.start_minute
            and window.end_minute > 0
            and window.start_minute < problem.horizon_minutes
        ]
        if not valid_windows:
            reasons.append(f"Resource {resource.id} has no usable calendar windows within the horizon")
        for capability in resource.capabilities:
            capability_to_resources.setdefault(capability, []).append((resource, valid_windows))

    for operation in problem.operations:
        eligible = capability_to_resources.get(operation.capability, [])
        if not eligible:
            reasons.append(
                f"Operation {operation.product_id} step {operation.step_index} requires capability {operation.capability}, but no resource provides it"
            )
            continue
        if not any(window.duration_minutes >= operation.duration_minutes for _, windows in eligible for window in windows):
            reasons.append(
                f"Operation {operation.product_id} step {operation.step_index} duration {operation.duration_minutes} minutes cannot fit in any eligible working window"
            )

    return reasons
