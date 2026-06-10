"""Pure resolution rules (FR-RESOLVE-1). The engine feeds in closes; these
functions return a Verdict with full receipts in `detail`.

threshold_pct is signed: target = reference_close × (1 + threshold_pct/100).
"above" claims are TRUE when close > target; "below" when close < target.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from typing import Any

from aegis.core.types import ClaimType, Outcome

# VOID when more than half the horizon's trading days have no price (halt rule)
MAX_MISSING_FRACTION = 0.5


@dataclass(frozen=True)
class Verdict:
    outcome: Outcome
    actual_value: float | None
    detail: dict[str, Any]


def target_price(reference_close: float, threshold_pct: float) -> float:
    return reference_close * (1 + threshold_pct / 100)


def _hit(close: float, target: float, direction: str) -> bool:
    return close > target if direction == "above" else close < target


def resolve_close_vs_reference(
    direction: str,
    threshold_pct: float,
    reference_close: float,
    horizon_days: list[date],
    closes: Mapping[date, float],
) -> Verdict:
    """TRUE iff the close on the final horizon day beats the target."""
    resolve_day = horizon_days[-1]
    target = target_price(reference_close, threshold_pct)
    missing = [d for d in horizon_days if d not in closes]
    final_close = closes.get(resolve_day)
    detail: dict[str, Any] = {
        "claim_type": ClaimType.CLOSE_VS_REFERENCE.value,
        "reference_close": reference_close,
        "target": round(target, 4),
        "direction": direction,
        "resolve_day": resolve_day.isoformat(),
        "missing_days": [d.isoformat() for d in missing],
    }
    if final_close is None:
        detail["void_reason"] = "missing close on resolve day"
        return Verdict(Outcome.VOID, None, detail)
    if len(missing) / len(horizon_days) > MAX_MISSING_FRACTION:
        detail["void_reason"] = "halt: >50% of horizon days missing prices"
        return Verdict(Outcome.VOID, final_close, detail)
    outcome = Outcome.TRUE if _hit(final_close, target, direction) else Outcome.FALSE
    detail["final_close"] = final_close
    return Verdict(outcome, final_close, detail)


def resolve_touch_within_horizon(
    direction: str,
    threshold_pct: float,
    reference_close: float,
    horizon_days: list[date],
    closes: Mapping[date, float],
) -> Verdict:
    """TRUE on the first close beyond the target on ANY horizon day (FR-PRED-2)."""
    target = target_price(reference_close, threshold_pct)
    missing = [d for d in horizon_days if d not in closes]
    detail: dict[str, Any] = {
        "claim_type": ClaimType.TOUCH_WITHIN_HORIZON.value,
        "reference_close": reference_close,
        "target": round(target, 4),
        "direction": direction,
        "missing_days": [d.isoformat() for d in missing],
    }
    for d in horizon_days:
        close = closes.get(d)
        if close is not None and _hit(close, target, direction):
            detail["touched_on"] = d.isoformat()
            return Verdict(Outcome.TRUE, close, detail)
    if len(missing) / len(horizon_days) > MAX_MISSING_FRACTION:
        detail["void_reason"] = "halt: >50% of horizon days missing prices"
        return Verdict(Outcome.VOID, None, detail)
    last_close = next((closes[d] for d in reversed(horizon_days) if d in closes), None)
    if last_close is None:
        detail["void_reason"] = "no prices in horizon window"
        return Verdict(Outcome.VOID, None, detail)
    return Verdict(Outcome.FALSE, last_close, detail)


def resolve_claim(
    claim_type: str,
    direction: str,
    threshold_pct: float,
    reference_close: float,
    horizon_days: list[date],
    closes: Mapping[date, float],
) -> Verdict:
    if not horizon_days:
        return Verdict(Outcome.VOID, None, {"void_reason": "empty horizon window"})
    if claim_type == ClaimType.CLOSE_VS_REFERENCE.value:
        return resolve_close_vs_reference(
            direction, threshold_pct, reference_close, horizon_days, closes
        )
    if claim_type == ClaimType.TOUCH_WITHIN_HORIZON.value:
        return resolve_touch_within_horizon(
            direction, threshold_pct, reference_close, horizon_days, closes
        )
    return Verdict(Outcome.VOID, None, {"void_reason": f"unknown claim type {claim_type}"})
