from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class WorkWindow:
    start_minute: int
    end_minute: int

    @property
    def duration_minutes(self) -> int:
        return max(0, self.end_minute - self.start_minute)


@dataclass(frozen=True)
class Resource:
    id: str
    capabilities: frozenset[str]
    calendar: tuple[WorkWindow, ...]


@dataclass(frozen=True)
class Operation:
    product_id: str
    step_index: int
    capability: str
    duration_minutes: int
    family: str

    @property
    def key(self) -> tuple[str, int]:
        return self.product_id, self.step_index


@dataclass(frozen=True)
class Job:
    id: str
    family: str
    due_minute: int
    operations: tuple[Operation, ...]


@dataclass(frozen=True)
class SchedulingProblem:
    horizon_start: datetime
    horizon_end: datetime
    horizon_minutes: int
    resources: tuple[Resource, ...]
    jobs: tuple[Job, ...]
    changeover_minutes: dict[tuple[str, str], int]
    objective_mode: str
    time_limit_seconds: int

    @property
    def operations(self) -> tuple[Operation, ...]:
        return tuple(operation for job in self.jobs for operation in job.operations)

    def operation_by_key(self) -> dict[tuple[str, int], Operation]:
        return {operation.key: operation for operation in self.operations}

    def job_by_id(self) -> dict[str, Job]:
        return {job.id: job for job in self.jobs}


@dataclass(frozen=True)
class Assignment:
    product_id: str
    step_index: int
    capability: str
    family: str
    resource_id: str
    start_minute: int
    end_minute: int

    @property
    def duration_minutes(self) -> int:
        return self.end_minute - self.start_minute

    @property
    def operation_key(self) -> tuple[str, int]:
        return self.product_id, self.step_index


@dataclass(frozen=True)
class Schedule:
    assignments: tuple[Assignment, ...]


@dataclass(frozen=True)
class Kpis:
    tardiness_minutes: int
    changeover_count: int
    changeover_minutes: int
    makespan_minutes: int
    utilization_pct: dict[str, int]
