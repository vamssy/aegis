"""Orchestration entry points shared by the CLI and the API (FR-OPS-1/2)."""

from __future__ import annotations

from datetime import date
from typing import Any

import structlog

from aegis.bootstrap import App
from aegis.core.types import ANALYST_IDS, LIVE_EXPERIMENT_ID
from aegis.data.broker import DataBroker
from aegis.data.bundle import DataMode
from aegis.debate.session import SessionConfig, SessionResult, run_session
from aegis.llm.factory import model_for_stage
from aegis.reflect.retriever import make_reflection_search
from aegis.reflect.writer import ReflectionEngine
from aegis.replay.loop import build_close_series
from aegis.resolve.engine import ResolutionBatchResult, resolve_due
from aegis.scoring.audits import (
    process_outcome_correlation,
    reward_hacking_report,
)
from aegis.scoring.brier import PO
from aegis.scoring.snapshots import ScoreMaterializer, base_rate_table_for_experiment

log = structlog.get_logger()


def _broker(app: App, as_of: date, data_mode: DataMode) -> DataBroker:
    return DataBroker(
        as_of,
        app.cache,
        app.bundle(data_mode),
        app.calendar,
        sector_map=app.sector_map,
    )


async def run_live_session(
    app: App,
    experiment_id: str = LIVE_EXPERIMENT_ID,
    as_of: date | None = None,
    data_mode: DataMode = "real",
    stream_events: bool = True,
    k: int | None = None,
) -> SessionResult:
    as_of = as_of or app.calendar.latest_completed()
    broker = _broker(app, as_of, data_mode)
    cfg = SessionConfig(
        experiment_id=experiment_id,
        universe=app.universe,
        sector_map=app.sector_map,
        k=k or int(app.settings.universe_config.get("shortlist_k", 5)),
        screen_weights=app.settings.universe_config.get("screen_weights"),
        stream_events=stream_events,
        check_monthly_cap=(experiment_id == LIVE_EXPERIMENT_ID),
    )
    return await run_session(
        as_of,
        cfg,
        llm=app.llm,
        broker=broker,
        repos=app.repos,
        calendar=app.calendar,
        prompts=app.prompts,
        budget_config=app.budget_config,
        scoring_config=app.scoring_config,
        reflection_search=make_reflection_search(app.repos, app.embedder, experiment_id),
    )


def run_resolution_and_scoring(
    app: App,
    experiment_id: str = LIVE_EXPERIMENT_ID,
    as_of: date | None = None,
    data_mode: DataMode = "real",
) -> ResolutionBatchResult:
    as_of = as_of or app.calendar.latest_completed()
    run_id = app.repos.runs.start("resolve", experiment_id)
    broker = _broker(app, as_of, data_mode)
    batch = resolve_due(broker, app.repos, experiment_id, as_of, app.calendar)
    bundle = app.bundle(data_mode)
    table = base_rate_table_for_experiment(
        app.repos,
        experiment_id,
        build_close_series(bundle, app.universe, as_of),
    )
    materializer = ScoreMaterializer(
        repos=app.repos, scoring_config=app.scoring_config, sector_map=app.sector_map
    )
    rows = materializer.materialize(experiment_id, as_of, table)
    app.repos.runs.finish(
        run_id,
        "complete",
        detail={
            "as_of": as_of.isoformat(),
            "resolved": batch.resolved,
            "voided": batch.voided,
            "score_rows": rows,
        },
    )
    return batch


async def run_reflection_batch(
    app: App,
    experiment_id: str = LIVE_EXPERIMENT_ID,
    as_of: date | None = None,
    data_mode: DataMode = "real",
) -> int:
    as_of = as_of or app.calendar.latest_completed()
    run_id = app.repos.runs.start("reflect", experiment_id)
    engine = ReflectionEngine(
        repos=app.repos,
        llm=app.llm,
        embedder=app.embedder,
        reflection_prompt=(app.settings.aegis_prompts_dir / "reflection" / "v1.md").read_text(),
        scoring_config=app.scoring_config,
        budget_config=app.budget_config,
        universe=app.universe,
        reflect_model=model_for_stage(app.budget_config, "reflect"),
    )
    written = await engine.run_batch(experiment_id, as_of, _broker(app, as_of, data_mode))
    app.repos.runs.finish(run_id, "complete", detail={"reflections": written})
    return written


async def run_audits(
    app: App,
    experiment_id: str,
    as_of: date | None = None,
) -> dict[str, Any]:
    """Process–outcome correlation, reward-hacking audit, critic drift —
    written to research_metrics for the dashboard research pages."""
    as_of = as_of or app.calendar.latest_completed()
    results: dict[str, Any] = {}

    rows = app.repos.db.fetch_all(
        """
        select c.composite,
               power(p.probability - case when r.outcome = 'TRUE' then 1 else 0 end, 2) as contribution
        from critic_scores c
        join debates d on d.id = c.debate_id
        join sessions s on s.id = d.session_id
        join predictions p on p.debate_id = c.debate_id and p.agent_id = c.agent_id
        join resolutions r on r.prediction_id = p.id
        where s.experiment_id = %s and r.outcome in ('TRUE','FALSE')
        """,
        (experiment_id,),
    )
    if len(rows) >= 5:
        report = process_outcome_correlation(
            [float(r["composite"]) for r in rows],
            [float(r["contribution"]) for r in rows],
        )
        results["process_outcome_spearman"] = {
            "rho": round(report.rho, 4),
            "p_value": round(report.p_value, 5),
            "ci_low": round(report.ci_low, 4),
            "ci_high": round(report.ci_high, 4),
            "n": report.n,
        }
        app.repos.research_metrics.upsert(
            experiment_id,
            "process_outcome_spearman",
            as_of,
            results["process_outcome_spearman"],
        )

    hacking: dict[str, Any] = {}
    for agent_id in (*ANALYST_IDS, "house"):
        pairs = [
            PO(p.probability, p.o)
            for p in app.repos.predictions.resolved_pairs(experiment_id, agent_id)
        ]
        if pairs:
            hacking[agent_id] = reward_hacking_report(pairs)
    if hacking:
        results["reward_hacking_audit"] = hacking
        app.repos.research_metrics.upsert(experiment_id, "reward_hacking_audit", as_of, hacking)

    from aegis.evolve.drift import critic_drift_audit

    drift = await critic_drift_audit(
        app.repos,
        app.llm,
        app.prompts["critic"],
        model_for_stage(app.budget_config, "critique"),
        experiment_id,
    )
    results["critic_drift_audit"] = drift
    app.repos.research_metrics.upsert(experiment_id, "critic_drift_audit", as_of, drift)
    return results
