"""Count-based rolling windows and the improvement headline (FR-SCORE-1, §13).

Windows are counted in resolved predictions (not calendar time) for statistical
stability. Pairs must be supplied in resolution order.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from aegis.scoring.brier import PO, brier, mean_brier


@dataclass(frozen=True, slots=True)
class WindowScore:
    end_index: int  # index into the resolution-ordered sequence (inclusive)
    n: int
    brier: float


@dataclass(frozen=True, slots=True)
class ImprovementReport:
    """Δ% = (B_W1 − B_Wlatest) / B_W1 with a bootstrap CI on the delta (§13)."""

    n_total: int
    window: int
    brier_first: float
    brier_latest: float
    delta_pct: float
    ci_low: float
    ci_high: float
    significant: bool  # CI excludes 0 → "improvement" may be claimed publicly


def rolling_series(pairs: Sequence[PO], window: int = 30) -> list[WindowScore]:
    """Trailing mean Brier at each resolution index once `window` pairs exist."""
    out: list[WindowScore] = []
    if len(pairs) < window:
        return out
    contribs = [brier(x.p, x.o) for x in pairs]
    acc = sum(contribs[:window])
    out.append(WindowScore(end_index=window - 1, n=window, brier=acc / window))
    for i in range(window, len(pairs)):
        acc += contribs[i] - contribs[i - window]
        out.append(WindowScore(end_index=i, n=window, brier=acc / window))
    return out


def improvement_headline(
    pairs: Sequence[PO],
    window: int = 30,
    resamples: int = 1000,
    alpha: float = 0.10,
    rng: np.random.Generator | None = None,
) -> ImprovementReport | None:
    """Compare the first `window` resolved predictions against the latest `window`.

    Returns None when fewer than 2×window pairs exist (windows would overlap).
    CI is a percentile bootstrap on Δ% resampling each window independently.
    """
    if len(pairs) < 2 * window:
        return None
    rng = rng or np.random.default_rng(42)
    first = pairs[:window]
    latest = pairs[-window:]
    b_first = mean_brier(first)
    b_latest = mean_brier(latest)
    delta_pct = (b_first - b_latest) / b_first

    c_first = np.array([brier(x.p, x.o) for x in first])
    c_latest = np.array([brier(x.p, x.o) for x in latest])
    deltas = np.empty(resamples)
    for i in range(resamples):
        bf = float(np.mean(rng.choice(c_first, size=window, replace=True)))
        bl = float(np.mean(rng.choice(c_latest, size=window, replace=True)))
        deltas[i] = (bf - bl) / bf if bf > 0 else 0.0
    lo = float(np.quantile(deltas, alpha / 2))
    hi = float(np.quantile(deltas, 1 - alpha / 2))
    return ImprovementReport(
        n_total=len(pairs),
        window=window,
        brier_first=b_first,
        brier_latest=b_latest,
        delta_pct=delta_pct,
        ci_low=lo,
        ci_high=hi,
        significant=lo > 0 or hi < 0,
    )
