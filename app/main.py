from fastapi import FastAPI
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.adapters.client_a import client_a_to_problem
from app.api.schemas_client_a import ClientARequest, ScheduleResponse
from app.infeasibility.diagnostics import diagnose
from app.kpis.calculator import calculate_kpis
from app.scheduler.cp_sat_solver import SolverResultStatus, solve
from app.validation.invariants import validate_schedule

app = FastAPI(title="Harmony Production Scheduler")
app.mount("/ui", StaticFiles(directory="app/ui", html=True), name="ui")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/")
def root() -> RedirectResponse:
    return RedirectResponse(url="/ui/")


@app.post("/schedule", response_model=ScheduleResponse)
def schedule(request: ClientARequest) -> ScheduleResponse:
    problem = client_a_to_problem(request)
    reasons = diagnose(problem)
    if reasons:
        return JSONResponse(status_code=409, content={"error": "infeasible", "why": reasons})

    result = solve(problem)
    if result.status == SolverResultStatus.INFEASIBLE:
        return JSONResponse(
            status_code=409,
            content={
                "error": "infeasible",
                "why": [
                    "No feasible schedule satisfies all precedence, calendar, resource, and changeover constraints"
                ],
            },
        )
    if result.status == SolverResultStatus.UNKNOWN or result.schedule is None:
        return JSONResponse(
            status_code=504,
            content={
                "error": "no_solution_within_time_limit",
                "why": ["Solver did not find a feasible schedule within the time limit"],
            },
        )

    validate_schedule(problem, result.schedule)
    kpis = calculate_kpis(problem, result.schedule)
    return ScheduleResponse.from_domain(problem, result.schedule, kpis)
