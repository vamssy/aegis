"""Research audits: process–outcome correlation (FR-CRITIC-4), Murphy
decomposition + reward-hacking detection (FR-CONTAM-3), and the critic drift
audit (FR-CRITIC-5). Results land in research_metrics for the dashboard."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import numpy as np
from scipy import stats

from aegis.scoring.brier import PO, brier
from aegis.scoring.calibration import calibration_bins

# ---------- process–outcome correlation (the flagship research artifact) ----------


@dataclass(frozen=True)
class SpearmanReport:
    rho: float
    p_value: float
    ci_low: float
    ci_high: float
    n: int


def process_outcome_correlation(
    critic_composites: Sequence[float],
    brier_contributions: Sequence[float],
    resamples: int = 1000,
    alpha: float = 0.10,
    rng: np.random.Generator | None = None,
) -> SpearmanReport:
    """Spearman ρ between critic process scores and Brier contributions, with a
    bootstrap CI. Note: a NEGATIVE ρ means better process ↔ lower (better) Brier."""
    if len(critic_composites) != len(brier_contributions):
        raise ValueError("inputs must align")
    n = len(critic_composites)
    if n < 5:
        raise ValueError("need at least 5 paired observations")
    rng = rng or np.random.default_rng(42)
    x = np.asarray(critic_composites, dtype=float)
    y = np.asarray(brier_contributions, dtype=float)
    rho, p_value = stats.spearmanr(x, y)
    rhos = np.empty(resamples)
    idx = np.arange(n)
    for i in range(resamples):
        sample = rng.choice(idx, size=n, replace=True)
        r, _ = stats.spearmanr(x[sample], y[sample])
        rhos[i] = r if not np.isnan(r) else 0.0
    return SpearmanReport(
        rho=float(rho) if not np.isnan(rho) else 0.0,
        p_value=float(p_value) if not np.isnan(p_value) else 1.0,
        ci_low=float(np.quantile(rhos, alpha / 2)),
        ci_high=float(np.quantile(rhos, 1 - alpha / 2)),
        n=n,
    )


# ---------- Murphy decomposition & reward hacking ----------


@dataclass(frozen=True)
class MurphyDecomposition:
    """brier = reliability − resolution + uncertainty (binned)."""

    reliability: float
    resolution: float
    uncertainty: float
    brier: float
    n: int


def discrimination_decomposition(pairs: Sequence[PO]) -> MurphyDecomposition:
    if not pairs:
        raise ValueError("empty set")
    n = len(pairs)
    base_rate = sum(x.o for x in pairs) / n
    uncertainty = base_rate * (1 - base_rate)
    reliability = 0.0
    resolution = 0.0
    for b in calibration_bins(pairs):
        if b.n == 0:
            continue
        assert b.mean_confidence is not None and b.empirical_freq is not None
        weight = b.n / n
        reliability += weight * (b.mean_confidence - b.empirical_freq) ** 2
        resolution += weight * (b.empirical_freq - base_rate) ** 2
    return MurphyDecomposition(
        reliability=round(reliability, 5),
        resolution=round(resolution, 5),
        uncertainty=round(uncertainty, 5),
        brier=round(sum(brier(x.p, x.o) for x in pairs) / n, 5),
        n=n,
    )


def reward_hacking_report(pairs_in_order: Sequence[PO]) -> dict[str, Any]:
    """Detects base-rate farming: collapsing probability variance with flat
    resolution (discrimination) skill. Split-half comparison (FR-CONTAM-3)."""
    n = len(pairs_in_order)
    if n < 40:
        return {"flagged": False, "reason": f"insufficient data (n={n} < 40)", "n": n}
    half = n // 2
    first, second = list(pairs_in_order[:half]), list(pairs_in_order[half:])
    std_first = float(np.std([x.p for x in first]))
    std_second = float(np.std([x.p for x in second]))
    res_first = discrimination_decomposition(first).resolution
    res_second = discrimination_decomposition(second).resolution
    variance_collapsed = std_second < 0.5 * std_first
    discrimination_flat = res_second <= res_first + 0.005
    return {
        "flagged": bool(variance_collapsed and discrimination_flat),
        "p_std_first_half": round(std_first, 4),
        "p_std_second_half": round(std_second, 4),
        "resolution_first_half": res_first,
        "resolution_second_half": res_second,
        "n": n,
    }
