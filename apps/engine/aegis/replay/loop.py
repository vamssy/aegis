"""Replay harness (FR-REPLAY-1..4): day-by-day historical simulation with
strict point-in-time discipline. Days run sequentially (state evolves: weights,
reflections); debates within a day run in parallel. Each day interleaves
session → resolution → scoring exactly as live mode would."""

from __future__ import annotations

import time
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Protocol

import pandas as pd
import structlog

from aegis.agents.prompts import PromptVersion
from aegis.core.calendar import TradingCalendar
from aegis.core.types import ANALYST_IDS, ClaimType
from aegis.data.broker import DataBroker, ProviderBundle, prefetch_prices
from aegis.data.cache import ParquetCache
from aegis.debate.schemas import ClaimSpec
from aegis.debate.session import SessionConfig, run_session
from aegis.ledger.repos import Repos
from aegis.llm.base import LLMClient
from aegis.replay.blind import BlindContext
from aegis.resolve.engine import resolve_due
from aegis.scoring.baselines import BaseRateTable, compute_base_rate_table
from aegis.scoring.brier import PO
from aegis.scoring.snapshots import ScoreMaterializer
from aegis.scoring.windows import improvement_headline

log = structlog.get_logger()

BASE_RATE_HISTORY_YEARS = 5


class NightlyHook(Protocol):
    """Reflection engine (and future hooks) plug in here; runs after resolution."""

    async def __call__(self, experiment_id: str, day: date, broker: DataBroker) -> None: ...


@dataclass
class ReplayConfig:
    experiment_id: str
    start: date
    end: date
    universe: list[str]
    sector_map: dict[str, str]
    k: int = 5
    seed: int = 42
    data_mode: str = "synthetic"  # synthetic | real
    blind: bool = False
    aliases: dict[str, list[str]] = field(default_factory=dict)  # for the blind scrubber
    narrative_enabled: bool = False  # presentation-only; off by default in replay
    resume: bool = False
    screen_weights: dict[str, float] | None = None


@dataclass
class ReplayReport:
    experiment_id: str
    days_run: int
    days_skipped: int
    predictions: int
    resolved: int
    voided: int
    improvement: dict[str, Any] = field(default_factory=dict)
    wall_seconds: float = 0.0


class _BaseRateCache:
    """Incrementally extends the base-rate table as new claim specs appear."""

    def __init__(self, close_series: Mapping[str, pd.Series]) -> None:
        self._closes = close_series
        self._rates: dict = {}
        self._counts: dict = {}

    def table_for(self, repos: Repos, experiment_id: str) -> BaseRateTable:
        rows = repos.predictions.claims_in_experiment(experiment_id)
        new_claims = []
        for row in rows:
            claim = ClaimSpec(
                claim_type=ClaimType(row["claim_type"]),
                direction=row["direction"],
                threshold_pct=float(row["threshold_pct"]),
                horizon_days=row["horizon_days"],
            )
            key = (
                claim.claim_type.value,
                claim.direction,
                round(claim.threshold_pct, 3),
                claim.horizon_days,
            )
            if key not in self._rates:
                new_claims.append(claim)
        if new_claims:
            partial = compute_base_rate_table(self._closes, new_claims)
            self._rates.update(partial.rates)
            self._counts.update(partial.n_observations)
        return BaseRateTable(rates=dict(self._rates), n_observations=dict(self._counts))


def build_close_series(
    bundle: ProviderBundle,
    universe: list[str],
    end: date,
    years: int = BASE_RATE_HISTORY_YEARS,
) -> dict[str, pd.Series]:
    """History strictly BEFORE the replay window for base-rate computation."""
    start = end - timedelta(days=365 * years)
    series: dict[str, pd.Series] = {}
    for ticker in universe:
        df = bundle.prices.fetch_prices(ticker, start, end - timedelta(days=1))
        if not df.empty:
            series[ticker] = df.set_index("date")["close"]
    return series


async def run_replay(
    cfg: ReplayConfig,
    *,
    llm: LLMClient,
    repos: Repos,
    cache: ParquetCache,
    bundle: ProviderBundle,
    calendar: TradingCalendar,
    prompts: dict[str, PromptVersion],
    budget_config: dict[str, Any],
    scoring_config: dict[str, Any],
    cache_dir: Path | None = None,
    nightly_hooks: list[NightlyHook] | None = None,
    reflection_search_factory: Any = None,  # (broker) -> ReflectionSearchFn
    on_day_complete: Any = None,  # progress callback (day, idx, total)
) -> ReplayReport:
    t0 = time.monotonic()
    if repos.experiments.exists(cfg.experiment_id):
        if not cfg.resume:
            raise ValueError(f"experiment '{cfg.experiment_id}' exists; use a new tag or --resume")
    else:
        repos.experiments.create(
            cfg.experiment_id,
            "replay",
            {
                "start": cfg.start.isoformat(),
                "end": cfg.end.isoformat(),
                "universe": cfg.universe,
                "k": cfg.k,
                "seed": cfg.seed,
                "data_mode": cfg.data_mode,
                "blind": cfg.blind,
            },
        )

    offline = cfg.data_mode == "real"
    if offline:
        # network happens exactly once, here (FR-REPLAY-3)
        max_horizon_buffer = 35  # 21 trading days ≈ 31 calendar days
        prefetch_prices(
            cache,
            bundle.prices,
            cfg.universe,
            cfg.start,
            cfg.end + timedelta(days=max_horizon_buffer),
        )

    base_rates = _BaseRateCache(build_close_series(bundle, cfg.universe, cfg.start))
    materializer = ScoreMaterializer(
        repos=repos, scoring_config=scoring_config, sector_map=cfg.sector_map
    )

    days = calendar.trading_days(cfg.start, cfg.end)
    report = ReplayReport(
        experiment_id=cfg.experiment_id,
        days_run=0,
        days_skipped=0,
        predictions=0,
        resolved=0,
        voided=0,
    )
    for idx, day in enumerate(days):
        if cfg.resume and repos.sessions.exists(cfg.experiment_id, day):
            report.days_skipped += 1
            continue
        run_id = repos.runs.start("replay-day", cfg.experiment_id)
        broker = DataBroker(
            day, cache, bundle, calendar, sector_map=cfg.sector_map, offline=offline
        )
        blind_ctx = (
            BlindContext.create(cfg.universe, cfg.aliases, day, cfg.seed) if cfg.blind else None
        )
        session_cfg = SessionConfig(
            experiment_id=cfg.experiment_id,
            universe=cfg.universe,
            sector_map=cfg.sector_map,
            k=cfg.k,
            seed=cfg.seed,
            screen_weights=cfg.screen_weights,
            narrative_enabled=cfg.narrative_enabled,
            stream_events=False,
            blind=blind_ctx,
        )
        reflection_search = reflection_search_factory(broker) if reflection_search_factory else None
        result = await run_session(
            day,
            session_cfg,
            llm=llm,
            broker=broker,
            repos=repos,
            calendar=calendar,
            prompts=prompts,
            budget_config=budget_config,
            scoring_config=scoring_config,
            reflection_search=reflection_search,
        )
        batch = resolve_due(broker, repos, cfg.experiment_id, day, calendar)
        report.resolved += batch.resolved
        report.voided += batch.voided
        if batch.resolved or batch.voided:
            materializer.materialize(
                cfg.experiment_id, day, base_rates.table_for(repos, cfg.experiment_id)
            )
        for hook in nightly_hooks or []:
            await hook(cfg.experiment_id, day, broker)
        repos.runs.finish(
            run_id,
            "complete",
            detail={
                "day": day.isoformat(),
                "session_status": result.status,
                "resolved": batch.resolved,
                "voided": batch.voided,
            },
            tokens_in=result.tokens_in,
            tokens_out=result.tokens_out,
            cost_usd=result.cost_usd,
        )
        report.days_run += 1
        if on_day_complete:
            on_day_complete(day, idx + 1, len(days))

    row = repos.db.fetch_one(
        "select count(*) as n from predictions where experiment_id = %s",
        (cfg.experiment_id,),
    )
    report.predictions = int(row["n"]) if row else 0
    headline_window = int(scoring_config.get("windows", {}).get("headline", 30))
    for agent_id in (*ANALYST_IDS, "house"):
        pairs = [
            PO(p.probability, p.o)
            for p in repos.predictions.resolved_pairs(cfg.experiment_id, agent_id)
        ]
        headline = improvement_headline(pairs, window=headline_window)
        if headline is not None:
            report.improvement[agent_id] = {
                "n": headline.n_total,
                "brier_first": round(headline.brier_first, 4),
                "brier_latest": round(headline.brier_latest, 4),
                "delta_pct": round(headline.delta_pct * 100, 2),
                "ci_low_pct": round(headline.ci_low * 100, 2),
                "ci_high_pct": round(headline.ci_high * 100, 2),
                "significant": headline.significant,
            }
    report.wall_seconds = round(time.monotonic() - t0, 1)
    return report
