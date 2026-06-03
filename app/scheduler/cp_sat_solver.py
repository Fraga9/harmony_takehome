from dataclasses import dataclass
from enum import Enum
from typing import Any

from ortools.sat.python import cp_model

from app.domain.models import Assignment, Operation, Schedule, SchedulingProblem, WorkWindow
from app.scheduler.objectives import SolverVariables, apply_objective


class SolverResultStatus(str, Enum):
    OPTIMAL = "optimal"
    FEASIBLE = "feasible"
    INFEASIBLE = "infeasible"
    UNKNOWN = "unknown"


@dataclass(frozen=True)
class SolverResult:
    status: SolverResultStatus
    schedule: Schedule | None = None


@dataclass(frozen=True)
class _Alternative:
    operation: Operation
    resource_id: str
    window: WorkWindow
    start: Any
    end: Any
    presence: Any
    interval: Any


def solve(problem: SchedulingProblem) -> SolverResult:
    model = cp_model.CpModel()
    operations = problem.operations
    horizon = problem.horizon_minutes

    alternatives_by_operation: dict[tuple[str, int], list[_Alternative]] = {}
    resource_intervals: dict[str, list[Any]] = {resource.id: [] for resource in problem.resources}
    operation_start: dict[tuple[str, int], Any] = {}
    operation_end: dict[tuple[str, int], Any] = {}
    resource_presence: dict[tuple[tuple[str, int], str], Any] = {}

    for operation in operations:
        key = operation.key
        start = model.NewIntVar(0, horizon, f"start_{operation.product_id}_{operation.step_index}")
        end = model.NewIntVar(0, horizon, f"end_{operation.product_id}_{operation.step_index}")
        operation_start[key] = start
        operation_end[key] = end
        alternatives: list[_Alternative] = []

        for resource in problem.resources:
            if operation.capability not in resource.capabilities:
                continue
            resource_presence_key = (key, resource.id)
            resource_presence[resource_presence_key] = model.NewBoolVar(
                f"uses_{operation.product_id}_{operation.step_index}_{resource.id}"
            )
            window_presences = []
            for window_index, window in enumerate(resource.calendar):
                bounded_start = max(0, window.start_minute)
                bounded_end = min(horizon, window.end_minute)
                if bounded_end - bounded_start < operation.duration_minutes:
                    continue
                alt_presence = model.NewBoolVar(
                    f"presence_{operation.product_id}_{operation.step_index}_{resource.id}_{window_index}"
                )
                alt_start = model.NewIntVar(
                    bounded_start,
                    bounded_end - operation.duration_minutes,
                    f"alt_start_{operation.product_id}_{operation.step_index}_{resource.id}_{window_index}",
                )
                alt_end = model.NewIntVar(
                    bounded_start + operation.duration_minutes,
                    bounded_end,
                    f"alt_end_{operation.product_id}_{operation.step_index}_{resource.id}_{window_index}",
                )
                interval = model.NewOptionalIntervalVar(
                    alt_start,
                    operation.duration_minutes,
                    alt_end,
                    alt_presence,
                    f"interval_{operation.product_id}_{operation.step_index}_{resource.id}_{window_index}",
                )
                model.Add(alt_end == alt_start + operation.duration_minutes).OnlyEnforceIf(alt_presence)
                model.Add(start == alt_start).OnlyEnforceIf(alt_presence)
                model.Add(end == alt_end).OnlyEnforceIf(alt_presence)
                alternatives.append(
                    _Alternative(
                        operation=operation,
                        resource_id=resource.id,
                        window=window,
                        start=alt_start,
                        end=alt_end,
                        presence=alt_presence,
                        interval=interval,
                    )
                )
                window_presences.append(alt_presence)
                resource_intervals[resource.id].append(interval)

            if window_presences:
                model.Add(resource_presence[resource_presence_key] == sum(window_presences))
            else:
                model.Add(resource_presence[resource_presence_key] == 0)

        alternatives_by_operation[key] = alternatives
        model.Add(sum(alt.presence for alt in alternatives) == 1)
        model.Add(end == start + operation.duration_minutes)

    for intervals in resource_intervals.values():
        model.AddNoOverlap(intervals)

    for job in problem.jobs:
        for previous, current in zip(job.operations, job.operations[1:]):
            model.Add(operation_start[current.key] >= operation_end[previous.key])

    _add_changeover_constraints(model, problem, operations, operation_start, operation_end, resource_presence)
    apply_objective(
        model,
        problem,
        SolverVariables(operation_start=operation_start, operation_end=operation_end),
    )

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = float(problem.time_limit_seconds)
    solver.parameters.random_seed = 17
    solver.parameters.num_search_workers = 1

    status = solver.Solve(model)
    if status == cp_model.OPTIMAL:
        result_status = SolverResultStatus.OPTIMAL
    elif status == cp_model.FEASIBLE:
        result_status = SolverResultStatus.FEASIBLE
    elif status == cp_model.INFEASIBLE:
        return SolverResult(status=SolverResultStatus.INFEASIBLE)
    else:
        return SolverResult(status=SolverResultStatus.UNKNOWN)

    assignments = []
    for operation in operations:
        chosen = next(alt for alt in alternatives_by_operation[operation.key] if solver.BooleanValue(alt.presence))
        assignments.append(
            Assignment(
                product_id=operation.product_id,
                step_index=operation.step_index,
                capability=operation.capability,
                family=operation.family,
                resource_id=chosen.resource_id,
                start_minute=solver.Value(operation_start[operation.key]),
                end_minute=solver.Value(operation_end[operation.key]),
            )
        )

    return SolverResult(
        status=result_status,
        schedule=Schedule(assignments=tuple(sorted(assignments, key=lambda item: (item.product_id, item.step_index)))),
    )


def _add_changeover_constraints(
    model: cp_model.CpModel,
    problem: SchedulingProblem,
    operations: tuple[Operation, ...],
    operation_start: dict[tuple[str, int], Any],
    operation_end: dict[tuple[str, int], Any],
    resource_presence: dict[tuple[tuple[str, int], str], Any],
) -> None:
    for resource in problem.resources:
        resource_operations = [
            operation for operation in operations if (operation.key, resource.id) in resource_presence
        ]
        if not resource_operations:
            continue

        arcs = []
        present_vars = [resource_presence[(operation.key, resource.id)] for operation in resource_operations]
        no_operation_on_resource = model.NewBoolVar(f"no_ops_{resource.id}")
        model.Add(sum(present_vars) == 0).OnlyEnforceIf(no_operation_on_resource)
        model.Add(sum(present_vars) >= 1).OnlyEnforceIf(no_operation_on_resource.Not())
        arcs.append([0, 0, no_operation_on_resource])

        node_by_operation = {operation.key: index for index, operation in enumerate(resource_operations, start=1)}
        for operation in resource_operations:
            node = node_by_operation[operation.key]
            present = resource_presence[(operation.key, resource.id)]
            arcs.append([node, node, present.Not()])

            start_arc = model.NewBoolVar(f"arc_start_{resource.id}_{operation.product_id}_{operation.step_index}")
            end_arc = model.NewBoolVar(f"arc_end_{resource.id}_{operation.product_id}_{operation.step_index}")
            model.AddImplication(start_arc, present)
            model.AddImplication(end_arc, present)
            arcs.append([0, node, start_arc])
            arcs.append([node, 0, end_arc])

        for first in resource_operations:
            for second in resource_operations:
                if first.key == second.key:
                    continue
                arc = model.NewBoolVar(
                    f"arc_{resource.id}_{first.product_id}_{first.step_index}_{second.product_id}_{second.step_index}"
                )
                model.AddImplication(arc, resource_presence[(first.key, resource.id)])
                model.AddImplication(arc, resource_presence[(second.key, resource.id)])
                setup = problem.changeover_minutes.get((first.family, second.family), 0)
                model.Add(operation_start[second.key] >= operation_end[first.key] + setup).OnlyEnforceIf(arc)
                arcs.append([node_by_operation[first.key], node_by_operation[second.key], arc])

        model.AddCircuit(arcs)
