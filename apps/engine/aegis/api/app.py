"""FastAPI service (PRD §12): orchestration endpoints for GitHub Actions cron
plus a few public composite payloads. The dashboard reads views directly."""

from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import date
from typing import Annotated, Any

import structlog
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from pydantic import BaseModel

from aegis.bootstrap import App as AegisApp
from aegis.bootstrap import build_app
from aegis.core.types import LIVE_EXPERIMENT_ID
from aegis.ledger.repos import row_to_json_safe

log = structlog.get_logger()

_state: dict[str, AegisApp] = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    _state["app"] = build_app()
    yield
    _state["app"].close()


app = FastAPI(title="Aegis API", version="0.1.0", lifespan=lifespan)


def aegis() -> AegisApp:
    return _state["app"]


def require_service_token(
    authorization: Annotated[str | None, Header()] = None,
) -> None:
    expected = aegis().settings.aegis_service_token
    if authorization != f"Bearer {expected}":
        raise HTTPException(status_code=401, detail="invalid service token")


class RunRequest(BaseModel):
    experiment_id: str = LIVE_EXPERIMENT_ID
    as_of: date | None = None
    data_mode: str = "real"


@app.post("/runs/session", dependencies=[Depends(require_service_token)])
async def trigger_session(req: RunRequest) -> dict[str, Any]:
    from aegis.ops import run_live_session

    result = await run_live_session(
        aegis(),
        req.experiment_id,
        req.as_of,
        req.data_mode,  # type: ignore[arg-type]
    )
    return {
        "status": result.status,
        "as_of": result.as_of.isoformat(),
        "shortlist": result.shortlisted,
        "debates": len(result.debates),
        "cost_usd": result.cost_usd,
        "errors": result.errors,
    }


@app.post("/runs/resolve", dependencies=[Depends(require_service_token)])
async def trigger_resolve(req: RunRequest) -> dict[str, Any]:
    from aegis.ops import run_resolution_and_scoring

    batch = run_resolution_and_scoring(
        aegis(),
        req.experiment_id,
        req.as_of,
        req.data_mode,  # type: ignore[arg-type]
    )
    return {
        "resolved": batch.resolved,
        "voided": batch.voided,
        "skipped": batch.skipped,
        "outcomes": batch.outcomes,
    }


@app.post("/runs/reflect", dependencies=[Depends(require_service_token)])
async def trigger_reflect(req: RunRequest) -> dict[str, Any]:
    from aegis.ops import run_reflection_batch

    written = await run_reflection_batch(
        aegis(),
        req.experiment_id,
        req.as_of,
        req.data_mode,  # type: ignore[arg-type]
    )
    return {"reflections_written": written}


@app.get("/healthz")
async def healthz() -> dict[str, Any]:
    """Liveness + last-run summary (uptime receipts for the README badge)."""
    rows = aegis().repos.db.fetch_all(
        "select kind, status, started_at, finished_at, cost_usd from runs "
        "order by started_at desc nulls last limit 5"
    )
    return {"ok": True, "recent_runs": [row_to_json_safe(r) for r in rows]}


@app.get("/api/scoreboard")
async def scoreboard(experiment: str = Query(LIVE_EXPERIMENT_ID)) -> list[dict[str, Any]]:
    rows = aegis().repos.db.fetch_all(
        "select * from v_scoreboard where experiment_id = %s order by brier asc nulls last",
        (experiment,),
    )
    return [row_to_json_safe(r) for r in rows]


@app.get("/api/debates/{debate_id}")
async def debate_transcript(debate_id: str) -> dict[str, Any]:
    row = aegis().repos.db.fetch_one(
        "select * from v_debate_transcript where id = %s", (debate_id,)
    )
    if row is None:
        raise HTTPException(status_code=404, detail="debate not found")
    return row_to_json_safe(row)


@app.get("/api/agents/{agent_id}/calibration")
async def agent_calibration(
    agent_id: str, experiment: str = Query(LIVE_EXPERIMENT_ID)
) -> dict[str, Any]:
    row = aegis().repos.db.fetch_one(
        """
        select * from v_agent_windows
        where experiment_id = %s and agent_id = %s and window_kind = 'alltime'
        order by as_of desc limit 1
        """,
        (experiment, agent_id),
    )
    if row is None:
        raise HTTPException(status_code=404, detail="no scores for agent")
    series = aegis().repos.db.fetch_all(
        """
        select as_of, brier, ece, n from v_improvement_series
        where experiment_id = %s and agent_id = %s order by as_of
        """,
        (experiment, agent_id),
    )
    return {
        "latest": row_to_json_safe(row),
        "series": [row_to_json_safe(r) for r in series],
    }
