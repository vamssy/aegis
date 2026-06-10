"""Golden cases for resolution rules (FR-RESOLVE-1)."""

from datetime import date, timedelta

import pytest

from aegis.core.types import Outcome
from aegis.resolve.rules import resolve_claim, target_price

DAYS = [date(2026, 3, 13) + timedelta(days=i) for i in range(5)]  # pretend trading days
REF = 100.0


def test_target_price_signed_threshold() -> None:
    assert target_price(100.0, 2.0) == pytest.approx(102.0)
    assert target_price(100.0, -1.5) == pytest.approx(98.5)


def test_cvr_above_true() -> None:
    closes = dict.fromkeys(DAYS, 101.0) | {DAYS[-1]: 103.0}
    v = resolve_claim("CLOSE_VS_REFERENCE", "above", 2.0, REF, DAYS, closes)
    assert v.outcome is Outcome.TRUE
    assert v.actual_value == 103.0
    assert v.detail["final_close"] == 103.0


def test_cvr_above_false_at_target_boundary() -> None:
    # exactly at target is NOT above
    closes = dict.fromkeys(DAYS, 102.0)
    v = resolve_claim("CLOSE_VS_REFERENCE", "above", 2.0, REF, DAYS, closes)
    assert v.outcome is Outcome.FALSE


def test_cvr_below_negative_threshold_true() -> None:
    closes = dict.fromkeys(DAYS, 98.0)
    v = resolve_claim("CLOSE_VS_REFERENCE", "below", -1.5, REF, DAYS, closes)
    assert v.outcome is Outcome.TRUE  # 98.0 < 98.5


def test_cvr_intermediate_days_irrelevant() -> None:
    # spikes mid-window don't matter for CLOSE_VS_REFERENCE
    closes = dict.fromkeys(DAYS, 110.0) | {DAYS[-1]: 100.5}
    v = resolve_claim("CLOSE_VS_REFERENCE", "above", 2.0, REF, DAYS, closes)
    assert v.outcome is Outcome.FALSE


def test_cvr_missing_resolve_day_voids() -> None:
    closes = {d: 105.0 for d in DAYS[:-1]}
    v = resolve_claim("CLOSE_VS_REFERENCE", "above", 2.0, REF, DAYS, closes)
    assert v.outcome is Outcome.VOID
    assert "missing close" in v.detail["void_reason"]


def test_cvr_halt_voids() -> None:
    # 3 of 5 days missing (>50%) but resolve day present
    closes = {DAYS[0]: 101.0, DAYS[-1]: 103.0}
    v = resolve_claim("CLOSE_VS_REFERENCE", "above", 2.0, REF, DAYS, closes)
    assert v.outcome is Outcome.VOID
    assert "halt" in v.detail["void_reason"]


def test_touch_true_on_day_two() -> None:
    closes = dict.fromkeys(DAYS, 101.0) | {DAYS[1]: 102.5}
    v = resolve_claim("TOUCH_WITHIN_HORIZON", "above", 2.0, REF, DAYS, closes)
    assert v.outcome is Outcome.TRUE
    assert v.detail["touched_on"] == DAYS[1].isoformat()
    assert v.actual_value == 102.5


def test_touch_expiry_miss() -> None:
    closes = dict.fromkeys(DAYS, 101.0)
    v = resolve_claim("TOUCH_WITHIN_HORIZON", "above", 2.0, REF, DAYS, closes)
    assert v.outcome is Outcome.FALSE
    assert v.actual_value == 101.0  # last available close


def test_touch_below_direction() -> None:
    closes = dict.fromkeys(DAYS, 99.0) | {DAYS[2]: 97.0}
    v = resolve_claim("TOUCH_WITHIN_HORIZON", "below", -2.0, REF, DAYS, closes)
    assert v.outcome is Outcome.TRUE
    assert v.detail["touched_on"] == DAYS[2].isoformat()


def test_touch_resolves_true_despite_missing_days() -> None:
    # touch found before the halt fraction matters
    closes = {DAYS[0]: 103.0}
    v = resolve_claim("TOUCH_WITHIN_HORIZON", "above", 2.0, REF, DAYS, closes)
    assert v.outcome is Outcome.TRUE


def test_touch_halt_voids_without_touch() -> None:
    closes = {DAYS[0]: 101.0}
    v = resolve_claim("TOUCH_WITHIN_HORIZON", "above", 2.0, REF, DAYS, closes)
    assert v.outcome is Outcome.VOID


def test_empty_window_voids() -> None:
    v = resolve_claim("CLOSE_VS_REFERENCE", "above", 2.0, REF, [], {})
    assert v.outcome is Outcome.VOID


def test_unknown_claim_type_voids() -> None:
    v = resolve_claim("EARNINGS_BEAT", "above", 2.0, REF, DAYS, dict.fromkeys(DAYS, 105.0))
    assert v.outcome is Outcome.VOID
