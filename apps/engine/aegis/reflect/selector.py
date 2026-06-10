"""Notable-resolution selection (FR-IMPROVE-2): surprises (|p−o| ≥ 0.4) and
vindications (|p−o| ≤ 0.1 at extreme p), capped per night."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ReflectionCandidate:
    row: dict[str, Any]  # prediction ⋈ resolution row
    polarity: str  # "mistake" | "vindication"
    abs_error: float


def select_notable(
    rows: list[dict[str, Any]],
    surprise_abs_error: float = 0.40,
    vindication_abs_error: float = 0.10,
    vindication_extreme_p: float = 0.75,
    cap: int = 10,
) -> list[ReflectionCandidate]:
    candidates: list[ReflectionCandidate] = []
    for row in rows:
        if row["outcome"] not in ("TRUE", "FALSE"):
            continue
        p = float(row["probability"])
        o = 1.0 if row["outcome"] == "TRUE" else 0.0
        err = abs(p - o)
        if err >= surprise_abs_error:
            candidates.append(ReflectionCandidate(row, "mistake", err))
        elif err <= vindication_abs_error and (
            p >= vindication_extreme_p or p <= 1 - vindication_extreme_p
        ):
            candidates.append(ReflectionCandidate(row, "vindication", err))
    # most surprising first; vindications fill the remainder
    candidates.sort(key=lambda c: (-c.abs_error if c.polarity == "mistake" else 0, c.abs_error))
    return candidates[:cap]
