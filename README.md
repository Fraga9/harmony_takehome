# Harmony Take-Home Scheduler

Small FastAPI service that accepts Client A production scheduling input and returns one feasible schedule plus KPIs, or a structured infeasibility response.

## Run

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Open:

- API docs: `http://127.0.0.1:8000/docs`
- UI: `http://127.0.0.1:8000/`

## Tests

```bash
pytest
```

## Approach

The implementation uses Google OR-Tools CP-SAT. Each operation chooses exactly one eligible `(resource, calendar window)` alternative. The solver enforces eligibility, no-overlap, precedence, horizon bounds, non-preemption, calendar fit, and family-dependent changeovers.

Changeovers are modeled with a **per-resource circuit** (`AddCircuit`) over candidate operations. This means setup time is applied only between operations that are *actually consecutive* on the same resource, not between every pair of operations assigned to it.

Objectives live in a small registry in `app/scheduler/objectives.py`. Supported objective modes:

- `min_tardiness`: minimizes total tardiness across all products.
- `min_makespan`: minimizes the latest completion time across all assignments.

Internally, all times are represented as integer minutes from `horizon.start`. Datetimes are parsed and serialized only at the API boundary.

## Request Flow

```text
Client A JSON
  -> Pydantic request validation
  -> Client A adapter
  -> canonical SchedulingProblem
  -> infeasibility pre-checks
  -> CP-SAT scheduler
  -> invariant validation
  -> KPI calculation
  -> JSON response
```

## API Contract

`POST /schedule`

Success — `200`:

```json
{
  "assignments": [],
  "kpis": {
    "tardiness_minutes": 0,
    "changeover_count": 0,
    "changeover_minutes": 0,
    "makespan_minutes": 0,
    "utilization_pct": {}
  }
}
```

Infeasible — `409`:

```json
{ "error": "infeasible", "why": ["..."] }
```

No solution within time limit — `504`:

```json
{ "error": "no_solution_within_time_limit", "why": ["Solver did not find a feasible schedule within the time limit"] }
```

## Canonical Model

The scheduler never consumes the Client A wire shape directly. Client-specific fields are mapped into canonical objects such as `SchedulingProblem`, `Job`, `Operation`, `Resource`, and `WorkWindow`.

This keeps the core scheduler independent from ERP/client schemas.

## Extension Points

- **New client schema:** add a new Pydantic request model and an adapter that maps it into `SchedulingProblem`. The scheduler, KPI calculator, and validators do not change — client-specific fields die in the adapter.
- **New objective:** add a builder function in `app/scheduler/objectives.py` and register it in `OBJECTIVES`. No solver changes required.
- **New constraint:** add the CP-SAT constraint in the scheduler and add a matching invariant check in `app/validation` if it affects output correctness.
- **Maintenance windows / frozen zones:** represent them by splitting resource calendar windows before solving — the existing "operation fits in one window" modeling handles the rest for free.

## Bonus Implemented

- **Tiny visualization:** static UI with a Gantt by resource, assignment table, KPIs, per-resource utilization, and an objective selector.
- **Alternative objective mode:** `min_makespan` alongside `min_tardiness`.
- **Cleaner infeasibility diagnostics:** pre-solver checks for unsupported objectives, missing capabilities, unusable calendars, and operations that cannot fit any eligible window.

## Assumptions and Tradeoffs

- A `FEASIBLE` CP-SAT solution is accepted if optimality is not proven within `settings.time_limit_seconds`.
- If CP-SAT returns `UNKNOWN`, the service returns `504` with `no_solution_within_time_limit`; this is intentionally distinct from infeasible (feasibility is unproven, not ruled out).
- Utilization excludes changeover time from the numerator, per the prompt; the denominator is each resource's available calendar minutes clipped to the horizon.
- Determinism: fixed solver seed, single search worker, and output sorted by `(product, step_index)`.

## Limitations

- Infeasibility explanations are pre-check based plus a generic solver fallback; they are not complete CP-SAT conflict explanations.
- Changeovers are not returned as separate assignments; they are inferred from gaps between consecutive assignments on a resource.
- Missing changeover matrix pairs default to `0` setup minutes.
- The service is stateless and does not persist schedules.
