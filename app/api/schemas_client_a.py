from datetime import datetime, timedelta

from pydantic import BaseModel, Field, model_validator

from app.domain.models import Kpis, Schedule, SchedulingProblem


class HorizonRequest(BaseModel):
    start: datetime
    end: datetime


class ResourceRequest(BaseModel):
    id: str
    capabilities: list[str]
    calendar: list[tuple[datetime, datetime]]


class ChangeoverMatrixRequest(BaseModel):
    values: dict[str, int]


class RouteStepRequest(BaseModel):
    capability: str
    duration_minutes: int = Field(gt=0)


class ProductRequest(BaseModel):
    id: str
    family: str
    due: datetime
    route: list[RouteStepRequest] = Field(min_length=1)


class SettingsRequest(BaseModel):
    time_limit_seconds: int = Field(default=30, gt=0)
    objective_mode: str = "min_tardiness"


class ClientARequest(BaseModel):
    horizon: HorizonRequest
    resources: list[ResourceRequest] = Field(min_length=1)
    changeover_matrix_minutes: ChangeoverMatrixRequest
    products: list[ProductRequest] = Field(min_length=1)
    settings: SettingsRequest

    @model_validator(mode="after")
    def validate_horizon(self) -> "ClientARequest":
        if self.horizon.end <= self.horizon.start:
            raise ValueError("horizon.end must be after horizon.start")
        return self


class AssignmentResponse(BaseModel):
    product: str
    step_index: int
    capability: str
    resource: str
    start: datetime
    end: datetime


class KpisResponse(BaseModel):
    tardiness_minutes: int
    changeover_count: int
    changeover_minutes: int
    makespan_minutes: int
    utilization_pct: dict[str, int]


class ScheduleResponse(BaseModel):
    assignments: list[AssignmentResponse]
    kpis: KpisResponse

    @classmethod
    def from_domain(cls, problem: SchedulingProblem, schedule: Schedule, kpis: Kpis) -> "ScheduleResponse":
        assignments = []
        for assignment in sorted(schedule.assignments, key=lambda item: (item.product_id, item.step_index)):
            assignments.append(
                AssignmentResponse(
                    product=assignment.product_id,
                    step_index=assignment.step_index,
                    capability=assignment.capability,
                    resource=assignment.resource_id,
                    start=problem.horizon_start + timedelta(minutes=assignment.start_minute),
                    end=problem.horizon_start + timedelta(minutes=assignment.end_minute),
                )
            )
        return cls(
            assignments=assignments,
            kpis=KpisResponse(
                tardiness_minutes=kpis.tardiness_minutes,
                changeover_count=kpis.changeover_count,
                changeover_minutes=kpis.changeover_minutes,
                makespan_minutes=kpis.makespan_minutes,
                utilization_pct=kpis.utilization_pct,
            ),
        )
