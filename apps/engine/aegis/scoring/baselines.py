"""Baselines (FR-SCORE-1, non-negotiable): coin-flip and the base-rate forecaster.

The base-rate forecaster answers: "over 5 years of universe history, how often
was a claim with this type/direction/threshold/horizon true?" An agent that
can't beat it is honestly shown not beating it.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

import numpy as np
import pandas as pd

from aegis.core.types import ClaimType
from aegis.debate.schemas import ClaimSpec
from aegis.scoring.brier import PO, brier

BaseRateKey = tuple[str, str, float, int]  # (claim_type, direction, threshold_pct, horizon)


def _claim_key(claim: ClaimSpec) -> BaseRateKey:
    return (
        claim.claim_type.value,
        claim.direction,
        round(claim.threshold_pct, 3),
        claim.horizon_days,
    )


@dataclass(frozen=True)
class BaseRateTable:
    rates: Mapping[BaseRateKey, float]
    n_observations: Mapping[BaseRateKey, int]

    def rate_for(self, claim: ClaimSpec) -> float:
        """Falls back to 0.5 when the claim was never observed (logged upstream)."""
        return self.rates.get(_claim_key(claim), 0.5)


def _claim_true_frequency(closes: np.ndarray, claim: ClaimSpec) -> tuple[float, int]:
    """Frequency of the claim being TRUE across all anchor days in one close series.

    `closes` is a trading-day-ordered adjusted close array, so horizons are
    simple index offsets.
    """
    h = claim.horizon_days
    n = len(closes) - h
    if n <= 0:
        return 0.5, 0
    ref = closes[:n]
    target = ref * (1 + claim.threshold_pct / 100)

    if claim.claim_type is ClaimType.CLOSE_VS_REFERENCE:
        final = closes[h : h + n]
        hits = np.asarray(final > target if claim.direction == "above" else final < target)
    else:  # TOUCH_WITHIN_HORIZON: any close within (t, t+h] beyond the threshold
        windows = np.lib.stride_tricks.sliding_window_view(closes[1:], h)[:n]
        if claim.direction == "above":
            hits = np.asarray((windows > target[:, None]).any(axis=1))
        else:
            hits = np.asarray((windows < target[:, None]).any(axis=1))
    return float(np.mean(hits)), int(n)


def compute_base_rate_table(
    close_series: Mapping[str, pd.Series],
    claims: Iterable[ClaimSpec],
) -> BaseRateTable:
    """Pool the claim-true frequency across all universe tickers' histories."""
    rates: dict[BaseRateKey, float] = {}
    counts: dict[BaseRateKey, int] = {}
    for claim in claims:
        key = _claim_key(claim)
        if key in rates:
            continue
        hit_total = 0.0
        n_total = 0
        for series in close_series.values():
            arr = series.to_numpy(dtype=float)
            freq, n = _claim_true_frequency(arr, claim)
            hit_total += freq * n
            n_total += n
        rates[key] = hit_total / n_total if n_total else 0.5
        counts[key] = n_total
    return BaseRateTable(rates=rates, n_observations=counts)


def coin_flip_brier(pairs: Sequence[PO]) -> float:
    """Always-0.5 forecaster on the identical claim set. Constant 0.25 by algebra,
    computed anyway so the 'identical claim set' guarantee is structural."""
    if not pairs:
        raise ValueError("coin_flip_brier of empty set")
    return sum(brier(0.5, x.o) for x in pairs) / len(pairs)


def base_rate_brier(
    outcomes: Sequence[int],
    claims: Sequence[ClaimSpec],
    table: BaseRateTable,
) -> float:
    """Brier of the base-rate forecaster over the identical claim set."""
    if not outcomes:
        raise ValueError("base_rate_brier of empty set")
    if len(outcomes) != len(claims):
        raise ValueError("outcomes and claims must align")
    return sum(brier(table.rate_for(c), o) for o, c in zip(outcomes, claims, strict=False)) / len(
        outcomes
    )
