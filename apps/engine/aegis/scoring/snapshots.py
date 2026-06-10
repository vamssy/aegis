"""Materialize agent_scores rows (FR-SCORE-1/2, NFR-3): all statistics are
computed here in Python and pre-aggregated; views and the dashboard never do
scoring math. This module is also the single VOID-filtering chokepoint —
resolved_pairs() already excludes VOIDs."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from typing import Any

import numpy as np
import pandas as pd

from aegis.core.types import ALL_AGENT_IDS, ClaimType
from aegis.debate.schemas import ClaimSpec
from aegis.ledger.models import AgentScoreRow, ResolvedPair
from aegis.ledger.repos import Repos
from aegis.scoring.baselines import (
    BaseRateTable,
    base_rate_brier,
    coin_flip_brier,
    compute_base_rate_table,
)
from aegis.scoring.bootstrap import bootstrap_ci
from aegis.scoring.brier import PO, brier, mean_brier, mean_log_loss
from aegis.scoring.calibration import calibration_bins, ece


def _claim_of(pair: ResolvedPair) -> ClaimSpec:
    return ClaimSpec(
        claim_type=ClaimType(pair.claim_type),
        direction=pair.direction,  # type: ignore[arg-type]
        threshold_pct=pair.threshold_pct,
        horizon_days=pair.horizon_days,
    )


def base_rate_table_for_experiment(
    repos: Repos,
    experiment_id: str,
    close_series: Mapping[str, pd.Series],
) -> BaseRateTable:
    """Base rates over 5y of universe history for every claim spec used (§13)."""
    claims = [
        ClaimSpec(
            claim_type=ClaimType(row["claim_type"]),
            direction=row["direction"],
            threshold_pct=float(row["threshold_pct"]),
            horizon_days=row["horizon_days"],
        )
        for row in repos.predictions.claims_in_experiment(experiment_id)
    ]
    return compute_base_rate_table(close_series, claims)


@dataclass
class ScoreMaterializer:
    repos: Repos
    scoring_config: dict[str, Any]
    sector_map: dict[str, str]

    def _row(
        self,
        experiment_id: str,
        agent_id: str,
        window_kind: str,
        as_of: date,
        pairs: list[ResolvedPair],
        base_rates: BaseRateTable,
        rng: np.random.Generator,
    ) -> AgentScoreRow | None:
        if not pairs:
            return None
        pos = [PO(p.probability, p.o) for p in pairs]
        contribs = [brier(x.p, x.o) for x in pos]
        boot = self.scoring_config.get("bootstrap", {})
        ci_low, ci_high = bootstrap_ci(
            contribs,
            resamples=int(boot.get("resamples", 1000)),
            alpha=float(boot.get("alpha", 0.10)),
            rng=rng,
        )
        cal = self.scoring_config.get("calibration", {})
        bins = calibration_bins(
            pos,
            n_bins=int(cal.get("n_bins", 9)),
            p_min=float(cal.get("p_min", 0.05)),
            p_max=float(cal.get("p_max", 0.95)),
        )
        b = mean_brier(pos)
        return AgentScoreRow(
            experiment_id=experiment_id,
            agent_id=agent_id,
            window_kind=window_kind,
            as_of=as_of,
            n=len(pos),
            brier=round(b, 5),
            log_loss=round(mean_log_loss(pos), 5),
            ece=round(ece(pos), 5),
            bins=[
                {
                    "lo": s.lo,
                    "hi": s.hi,
                    "n": s.n,
                    "confidence": s.mean_confidence,
                    "frequency": s.empirical_freq,
                }
                for s in bins
            ],
            vs_baseline_coin=round(coin_flip_brier(pos), 5),
            vs_baseline_baserate=round(
                base_rate_brier([p.o for p in pairs], [_claim_of(p) for p in pairs], base_rates),
                5,
            ),
            ci_low=round(ci_low, 5),
            ci_high=round(ci_high, 5),
        )

    def materialize(
        self,
        experiment_id: str,
        as_of: date,
        base_rates: BaseRateTable,
    ) -> int:
        """Write one snapshot per (agent, window_kind) at `as_of`. Returns rows written."""
        boot = self.scoring_config.get("bootstrap", {})
        rng = np.random.default_rng(int(boot.get("seed", 42)))
        windows = self.scoring_config.get("windows", {}).get("rolling", [30, 60, 90])
        written = 0
        for agent_id in ALL_AGENT_IDS:
            if agent_id == "critic":
                continue
            pairs = self.repos.predictions.resolved_pairs(experiment_id, agent_id)
            if not pairs:
                continue
            candidates: list[tuple[str, list[ResolvedPair]]] = [("alltime", pairs)]
            for w in windows:
                if len(pairs) >= w:
                    candidates.append((f"rolling{w}", pairs[-w:]))
            by_sector: dict[str, list[ResolvedPair]] = {}
            by_horizon: dict[int, list[ResolvedPair]] = {}
            for p in pairs:
                by_sector.setdefault(self.sector_map.get(p.ticker, "unknown"), []).append(p)
                by_horizon.setdefault(p.horizon_days, []).append(p)
            candidates += [(f"sector:{s}", ps) for s, ps in by_sector.items()]
            candidates += [(f"horizon:{h}", ps) for h, ps in by_horizon.items()]
            for window_kind, subset in candidates:
                row = self._row(
                    experiment_id, agent_id, window_kind, as_of, subset, base_rates, rng
                )
                if row is not None:
                    self.repos.agent_scores.upsert(row)
                    written += 1
        return written
