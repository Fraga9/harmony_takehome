from app.domain.models import Assignment, Kpis, Schedule, SchedulingProblem


def calculate_kpis(problem: SchedulingProblem, schedule: Schedule) -> Kpis:
    assignments = list(schedule.assignments)
    if not assignments:
        return Kpis(0, 0, 0, 0, {resource.id: 0 for resource in problem.resources})

    job_by_id = problem.job_by_id()
    completion_by_job = {}
    for assignment in assignments:
        completion_by_job[assignment.product_id] = max(
            completion_by_job.get(assignment.product_id, 0), assignment.end_minute
        )

    tardiness = sum(max(0, completion_by_job[job.id] - job.due_minute) for job in problem.jobs)
    changeover_count, changeover_minutes = _calculate_changeovers(problem, assignments)
    makespan = max(item.end_minute for item in assignments) - min(item.start_minute for item in assignments)

    utilization = {}
    for resource in problem.resources:
        processing = sum(item.duration_minutes for item in assignments if item.resource_id == resource.id)
        available = sum(
            max(0, min(problem.horizon_minutes, window.end_minute) - max(0, window.start_minute))
            for window in resource.calendar
        )
        utilization[resource.id] = round((processing / available) * 100) if available else 0

    return Kpis(
        tardiness_minutes=tardiness,
        changeover_count=changeover_count,
        changeover_minutes=changeover_minutes,
        makespan_minutes=makespan,
        utilization_pct=utilization,
    )


def _calculate_changeovers(problem: SchedulingProblem, assignments: list[Assignment]) -> tuple[int, int]:
    count = 0
    minutes = 0
    for resource in problem.resources:
        resource_assignments = sorted(
            [assignment for assignment in assignments if assignment.resource_id == resource.id],
            key=lambda item: (item.start_minute, item.end_minute, item.product_id, item.step_index),
        )
        for previous, current in zip(resource_assignments, resource_assignments[1:]):
            setup = problem.changeover_minutes.get((previous.family, current.family), 0)
            if setup > 0:
                count += 1
                minutes += setup
    return count, minutes
