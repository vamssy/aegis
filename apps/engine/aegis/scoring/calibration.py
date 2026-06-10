"""Calibration measurement: reliability bins and ECE (PRD §13)."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from aegis.scoring.brier import PO


@dataclass(frozen=True, slots=True)
class BinStat:
    lo: float
    hi: float
    n: int
    mean_confidence: float | None  # None when bin is empty
    empirical_freq: float | None


def calibration_bins(
    pairs: Sequence[PO],
    n_bins: int = 9,
    p_min: float = 0.05,
    p_max: float = 0.95,
) -> list[BinStat]:
    """Bins [0.05–0.15) … [0.85–0.95]; the last bin is inclusive of p_max."""
    width = (p_max - p_min) / n_bins
    edges = [(p_min + i * width, p_min + (i + 1) * width) for i in range(n_bins)]
    bins: list[BinStat] = []
    for i, (lo, hi) in enumerate(edges):
        if i == n_bins - 1:
            members = [x for x in pairs if lo <= x.p <= hi]
        else:
            members = [x for x in pairs if lo <= x.p < hi]
        if members:
            bins.append(
                BinStat(
                    lo=round(lo, 6),
                    hi=round(hi, 6),
                    n=len(members),
                    mean_confidence=sum(x.p for x in members) / len(members),
                    empirical_freq=sum(x.o for x in members) / len(members),
                )
            )
        else:
            bins.append(
                BinStat(
                    lo=round(lo, 6), hi=round(hi, 6), n=0, mean_confidence=None, empirical_freq=None
                )
            )
    return bins


def ece(
    pairs: Sequence[PO],
    n_bins: int = 9,
    p_min: float = 0.05,
    p_max: float = 0.95,
) -> float:
    """Expected Calibration Error: Σᵢ (nᵢ/N)·|p̄ᵢ − fᵢ|. Empty bins contribute nothing."""
    if not pairs:
        raise ValueError("ece of empty set")
    total = len(pairs)
    acc = 0.0
    for b in calibration_bins(pairs, n_bins, p_min, p_max):
        if b.n > 0:
            assert b.mean_confidence is not None and b.empirical_freq is not None
            acc += (b.n / total) * abs(b.mean_confidence - b.empirical_freq)
    return acc
