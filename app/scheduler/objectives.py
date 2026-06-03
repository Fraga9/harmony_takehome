from dataclasses import dataclass
from typing import Any, Callable

from ortools.sat.python import cp_model

from app.domain.models import SchedulingProblem


@dataclass(frozen=True)
class SolverVariables:
    operation_start: dict[tuple[str, int], Any]
    operation_end: dict[tuple[str, int], Any]


ObjectiveBuilder = Callable[[cp_model.CpModel, SchedulingProblem, SolverVariables], None]


def apply_objective(model: cp_model.CpModel, problem: SchedulingProblem, variables: SolverVariables) -> None:
    try:
        builder = OBJECTIVES[problem.objective_mode]
    except KeyError as exc:
        raise ValueError(f"Unsupported objective_mode: {problem.objective_mode}") from exc
    builder(model, problem, variables)


def _apply_min_tardiness(model: cp_model.CpModel, problem: SchedulingProblem, variables: SolverVariables) -> None:
    tardiness_vars = []
    for job in problem.jobs:
        final_operation = job.operations[-1]
        tardiness = model.NewIntVar(0, problem.horizon_minutes * max(1, len(problem.jobs)), f"tardiness_{job.id}")
        model.Add(tardiness >= variables.operation_end[final_operation.key] - job.due_minute)
        model.Add(tardiness >= 0)
        tardiness_vars.append(tardiness)

    # Primary objective is total tardiness; sum of starts is a deterministic tie-breaker.
    primary_weight = (problem.horizon_minutes * max(1, len(problem.operations))) + 1
    model.Minimize((sum(tardiness_vars) * primary_weight) + sum(variables.operation_start.values()))


def _apply_min_makespan(model: cp_model.CpModel, problem: SchedulingProblem, variables: SolverVariables) -> None:
    makespan = model.NewIntVar(0, problem.horizon_minutes, "makespan")
    for end in variables.operation_end.values():
        model.Add(makespan >= end)

    # Primary objective is the latest completion time; sum of starts is a deterministic tie-breaker.
    primary_weight = (problem.horizon_minutes * max(1, len(problem.operations))) + 1
    model.Minimize((makespan * primary_weight) + sum(variables.operation_start.values()))


OBJECTIVES: dict[str, ObjectiveBuilder] = {
    "min_tardiness": _apply_min_tardiness,
    "min_makespan": _apply_min_makespan,
}
