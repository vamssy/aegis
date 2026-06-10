"""Golden tests for trading-day arithmetic (ADR-006).

Hand-checked against the official NYSE holiday schedule.
"""

from datetime import date, datetime, timezone

import pytest

from aegis.core.calendar import TradingCalendar


@pytest.fixture(scope="module")
def cal() -> TradingCalendar:
    return TradingCalendar()


def test_weekend_skipped(cal: TradingCalendar) -> None:
    # Fri 2026-06-05 + 1 trading day -> Mon 2026-06-08
    assert cal.add_trading_days(date(2026, 6, 5), 1) == date(2026, 6, 8)


def test_july_4th_2025(cal: TradingCalendar) -> None:
    # Independence Day 2025 observed Fri Jul 4. Thu Jul 3 + 1 -> Mon Jul 7.
    assert cal.add_trading_days(date(2025, 7, 3), 1) == date(2025, 7, 7)


def test_thanksgiving_2025(cal: TradingCalendar) -> None:
    # Thanksgiving Thu 2025-11-27. Wed Nov 26 + 1 -> Fri Nov 28; + 2 -> Mon Dec 1.
    assert cal.add_trading_days(date(2025, 11, 26), 1) == date(2025, 11, 28)
    assert cal.add_trading_days(date(2025, 11, 26), 2) == date(2025, 12, 1)


def test_year_end_2025(cal: TradingCalendar) -> None:
    # Christmas Thu 2025-12-25 and New Year Thu 2026-01-01 are holidays.
    assert cal.add_trading_days(date(2025, 12, 24), 1) == date(2025, 12, 26)
    assert cal.add_trading_days(date(2025, 12, 31), 1) == date(2026, 1, 2)


def test_five_day_horizon_plain_week(cal: TradingCalendar) -> None:
    # Mon 2026-06-01 + 5 trading days -> Mon 2026-06-08 (no holidays that week)
    assert cal.add_trading_days(date(2026, 6, 1), 5) == date(2026, 6, 8)


def test_non_trading_anchor(cal: TradingCalendar) -> None:
    # Anchor on a Saturday: next trading day is Monday.
    assert cal.add_trading_days(date(2026, 6, 6), 1) == date(2026, 6, 8)


def test_is_trading_day(cal: TradingCalendar) -> None:
    assert cal.is_trading_day(date(2026, 6, 9))  # Tuesday
    assert not cal.is_trading_day(date(2026, 6, 7))  # Sunday
    assert not cal.is_trading_day(date(2025, 12, 25))  # Christmas


def test_prev_trading_day(cal: TradingCalendar) -> None:
    assert cal.prev_trading_day(date(2026, 6, 8)) == date(2026, 6, 5)
    assert cal.prev_trading_day(date(2025, 7, 7)) == date(2025, 7, 3)


def test_trading_days_between(cal: TradingCalendar) -> None:
    # strictly after start, inclusive of end
    assert cal.trading_days_between(date(2026, 6, 1), date(2026, 6, 8)) == 5
    assert cal.trading_days_between(date(2026, 6, 1), date(2026, 6, 1)) == 0


def test_latest_completed_before_close(cal: TradingCalendar) -> None:
    # Tue 2026-06-09 14:00 UTC -> market not yet closed -> Mon 2026-06-08
    now = datetime(2026, 6, 9, 14, 0, tzinfo=timezone.utc)
    assert cal.latest_completed(now) == date(2026, 6, 8)


def test_latest_completed_after_close(cal: TradingCalendar) -> None:
    now = datetime(2026, 6, 9, 22, 0, tzinfo=timezone.utc)
    assert cal.latest_completed(now) == date(2026, 6, 9)


def test_latest_completed_weekend(cal: TradingCalendar) -> None:
    now = datetime(2026, 6, 7, 12, 0, tzinfo=timezone.utc)  # Sunday
    assert cal.latest_completed(now) == date(2026, 6, 5)
