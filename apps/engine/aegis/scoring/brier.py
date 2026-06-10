"""Brier and log-loss scoring (PRD §13). Pure functions; VOIDs are filtered upstream."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PO:
    """A resolved (probability, outcome) pair. o is 1 if the claim resolved TRUE."""

    p: float
    o: int


def brier(p: float, o: int) -> float:
    """Brier contribution: (p − o)². Lower is better; always-0.5 → 0.25."""
    return (p - o) ** 2


def log_loss(p: float, o: int) -> float:
    """−[o·ln p + (1−o)·ln(1−p)]. Finite because p ∈ [0.05, 0.95] (FR-PRED-3)."""
    return -(o * math.log(p) + (1 - o) * math.log(1 - p))


def mean_brier(pairs: Sequence[PO]) -> float:
    if not pairs:
        raise ValueError("mean_brier of empty set")
    return sum(brier(x.p, x.o) for x in pairs) / len(pairs)


def mean_log_loss(pairs: Sequence[PO]) -> float:
    if not pairs:
        raise ValueError("mean_log_loss of empty set")
    return sum(log_loss(x.p, x.o) for x in pairs) / len(pairs)


def skill_score(b_agent: float, b_baseline: float) -> float:
    """1 − B_agent / B_baseline. Positive means the agent beats the baseline."""
    if b_baseline == 0:
        raise ValueError("baseline Brier of 0 (perfect baseline) — skill undefined")
    return 1.0 - b_agent / b_baseline
