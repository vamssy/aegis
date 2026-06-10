"""Session orchestration: screen → K debates (concurrent) → persist + accounting
(FR-DATA-7, FR-DEBATE-6, FR-OPS-2/4, NFR-1)."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any
from uuid import UUID

import structlog

from aegis.agents.prompts import PromptVersion, load_prompt
from aegis.agents.tools import ReflectionSearchFn
from aegis.core.calendar import TradingCalendar
from aegis.core.errors import AegisError, BudgetExceededError, DataUnavailableError
from aegis.core.types import ANALYST_IDS
from aegis.data.broker import DataBroker
from aegis.data.screen import shortlist
from aegis.debate.events import DbEventSink, NullEventSink
from aegis.debate.graph import run_debate
from aegis.debate.nodes import DebateDeps, DebateState
from aegis.debate.synthesizer import compute_weights, rolling_brier
from aegis.ledger.repos import Repos
from aegis.llm.base import LLMClient
from aegis.llm.budget import BudgetLimits, CostTracker
from aegis.scoring.brier import PO

log = structlog.get_logger()

MAX_CONCURRENT_DEBATES = 5


@dataclass
class SessionConfig:
    experiment_id: str
    universe: list[str]
    sector_map: dict[str, str]
    k: int = 5
    seed: int = 42
    screen_weights: dict[str, float] | None = None
    narrative_enabled: bool = True
    stream_events: bool = False  # DbEventSink for the live viewer
    check_monthly_cap: bool = False  # live mode only
    blind: Any = None  # BlindContext | None (FR-CONTAM-2)


@dataclass
class SessionResult:
    session_id: UUID | None
    as_of: date
    status: str
    debates: list[DebateState] = field(default_factory=list)
    shortlisted: list[str] = field(default_factory=list)
    cost_usd: float = 0.0
    tokens_in: int = 0
    tokens_out: int = 0
    errors: list[str] = field(default_factory=list)


def load_all_prompts(prompts_dir: Path) -> dict[str, PromptVersion]:
    prompts = {agent: load_prompt(prompts_dir, agent) for agent in ANALYST_IDS}
    prompts["critic"] = load_prompt(prompts_dir, "critic")
    prompts["synthesizer_memo"] = load_prompt(prompts_dir, "synthesizer_memo")
    return prompts


def compute_agent_weights(
    repos: Repos | None, experiment_id: str, scoring_config: dict[str, Any]
) -> dict[str, float]:
    """Inverse-Brier weights from each agent's trailing resolved predictions
    (FR-SYNTH-1, FR-IMPROVE-1)."""
    synth = scoring_config.get("synthesizer", {})
    window = int(synth.get("weight_window", 60))
    min_n = int(synth.get("cold_start_min_n", 20))
    eps = float(synth.get("epsilon", 0.05))
    briers: dict[str, tuple[float | None, int]] = {}
    for agent_id in ANALYST_IDS:
        if repos is None:
            briers[agent_id] = (None, 0)
            continue
        pairs = [
            PO(p.probability, p.o)
            for p in repos.predictions.resolved_pairs(experiment_id, agent_id)
        ]
        briers[agent_id] = rolling_brier(pairs, window)
    return compute_weights(briers, epsilon=eps, min_n=min_n)


async def run_session(
    as_of: date,
    cfg: SessionConfig,
    *,
    llm: LLMClient,
    broker: DataBroker,
    repos: Repos | None,
    calendar: TradingCalendar,
    prompts: dict[str, PromptVersion],
    budget_config: dict[str, Any],
    scoring_config: dict[str, Any],
    reflection_search: ReflectionSearchFn | None = None,
) -> SessionResult:
    tracker = CostTracker(
        pricing=budget_config.get("pricing", {}),
        limits=BudgetLimits.from_config(budget_config),
        month_to_date_usd=(
            (lambda: repos.runs.month_to_date_cost()) if repos and cfg.check_monthly_cap else None
        ),
    )
    tracker.check_monthly_cap()

    if repos is not None and repos.sessions.exists(cfg.experiment_id, as_of):
        log.info("session_exists_skipping", experiment=cfg.experiment_id, as_of=str(as_of))
        return SessionResult(session_id=None, as_of=as_of, status="skipped")

    try:
        entries = shortlist(cfg.universe, broker, cfg.k, cfg.screen_weights)
    except DataUnavailableError as exc:
        return SessionResult(
            session_id=None, as_of=as_of, status="failed", errors=[f"screen: {exc}"]
        )
    shortlist_dump = [e.model_dump(mode="json") for e in entries]

    session_id: UUID | None = None
    run_id: UUID | None = None
    if repos is not None:
        session_id = repos.sessions.insert(cfg.experiment_id, as_of, shortlist_dump)
        run_id = repos.runs.start("session", cfg.experiment_id)

    weights = compute_agent_weights(repos, cfg.experiment_id, scoring_config)
    semaphore = asyncio.Semaphore(MAX_CONCURRENT_DEBATES)
    errors: list[str] = []

    async def one_debate(ticker: str) -> DebateState | None:
        async with semaphore:
            sink = (
                DbEventSink(repos, session_id, ticker)
                if cfg.stream_events and repos is not None and session_id is not None
                else NullEventSink()
            )
            deps = DebateDeps(
                llm=llm,
                broker=broker,
                calendar=calendar,
                prompts=prompts,
                budget_config=budget_config,
                scoring_config=scoring_config,
                tracker=tracker,
                experiment_id=cfg.experiment_id,
                session_id=session_id,
                seed=cfg.seed,
                agent_weights=weights,
                reflection_search=reflection_search,
                event_sink=sink,
                narrative_enabled=cfg.narrative_enabled,
                blind=cfg.blind,
            )
            try:
                return await run_debate(ticker, as_of, deps, repos)
            except BudgetExceededError as exc:
                # FR-DEBATE-6: partials discarded (persist is the last node), incident logged
                log.warning("debate_budget_breach", ticker=ticker, error=str(exc))
                errors.append(f"{ticker}: budget breach: {exc}")
                return None
            except AegisError as exc:
                log.warning("debate_failed", ticker=ticker, error=str(exc))
                errors.append(f"{ticker}: {exc}")
                return None

    states = await asyncio.gather(*(one_debate(e.ticker) for e in entries))
    debates = [s for s in states if s is not None]
    completed = [s for s in debates if not s.get("aborted")]
    status = "complete" if completed else "failed"

    if repos is not None and session_id is not None:
        repos.sessions.finish(session_id, status, round(tracker.session_cost_usd, 4))
        if run_id is not None:
            repos.runs.finish(
                run_id,
                status,
                detail={
                    "as_of": as_of.isoformat(),
                    "shortlist": [e.ticker for e in entries],
                    "debates_completed": len(completed),
                    "errors": errors,
                    "weights": weights,
                },
                tokens_in=tracker.tokens_in,
                tokens_out=tracker.tokens_out,
                cost_usd=round(tracker.session_cost_usd, 4),
            )

    return SessionResult(
        session_id=session_id,
        as_of=as_of,
        status=status,
        debates=debates,
        shortlisted=[e.ticker for e in entries],
        cost_usd=round(tracker.session_cost_usd, 4),
        tokens_in=tracker.tokens_in,
        tokens_out=tracker.tokens_out,
        errors=errors,
    )
