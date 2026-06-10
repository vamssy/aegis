"""Bootstrap confidence intervals (FR-SCORE-2). Seeded rng for reproducibility."""

from __future__ import annotations

from collections.abc import Callable, Sequence

import numpy as np


def bootstrap_ci(
    values: Sequence[float],
    stat: Callable[[np.ndarray], float] = np.mean,
    resamples: int = 1000,
    alpha: float = 0.10,
    rng: np.random.Generator | None = None,
) -> tuple[float, float]:
    """Percentile bootstrap CI for `stat` over `values`."""
    if len(values) == 0:
        raise ValueError("bootstrap_ci of empty set")
    rng = rng or np.random.default_rng(42)
    arr = np.asarray(values, dtype=float)
    stats = np.empty(resamples)
    for i in range(resamples):
        sample = rng.choice(arr, size=len(arr), replace=True)
        stats[i] = stat(sample)
    lo = float(np.quantile(stats, alpha / 2))
    hi = float(np.quantile(stats, 1 - alpha / 2))
    return lo, hi
