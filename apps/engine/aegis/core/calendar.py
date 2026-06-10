"""Trading-day arithmetic. The ONLY place horizon/calendar math lives (ADR-006).

Horizons are expressed in NYSE trading days (FR-DATA-8). Off-by-one bugs here
would corrupt every resolution, hence the golden tests in tests/unit/test_calendar.py.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone

import pandas as pd
import pandas_market_calendars as mcal

# NYSE close in UTC is 20:00 (EDT) or 21:00 (EST); we treat a trading day as
# "completed" only after 21:30 UTC to be safe in both regimes.
_COMPLETION_CUTOFF_UTC = time(21, 30)


class TradingCalendar:
    def __init__(self, exchange: str = "NYSE") -> None:
        self._cal = mcal.get_calendar(exchange)
        self._cache: dict[tuple[date, date], list[date]] = {}

    def trading_days(self, start: date, end: date) -> list[date]:
        """All trading days in [start, end], inclusive."""
        key = (start, end)
        if key not in self._cache:
            idx = self._cal.valid_days(start_date=start, end_date=end)
            self._cache[key] = [d.date() for d in idx]
        return self._cache[key]

    def is_trading_day(self, d: date) -> bool:
        return len(self.trading_days(d, d)) == 1

    def add_trading_days(self, d: date, n: int) -> date:
        """The n-th trading day strictly after d (n >= 1).

        d itself need not be a trading day. add_trading_days(Fri, 1) == Mon.
        """
        if n < 1:
            raise ValueError("n must be >= 1")
        # generous buffer: weekends + holidays never exceed ~2.5x calendar span
        horizon = d + timedelta(days=n * 3 + 30)
        days = [t for t in self.trading_days(d, horizon) if t > d]
        if len(days) < n:  # pragma: no cover - buffer is generous
            raise RuntimeError(f"calendar buffer too small for {d} + {n} trading days")
        return days[n - 1]

    def prev_trading_day(self, d: date) -> date:
        """The latest trading day strictly before d."""
        days = self.trading_days(d - timedelta(days=30), d - timedelta(days=1))
        if not days:  # pragma: no cover
            raise RuntimeError(f"no trading day found before {d}")
        return days[-1]

    def latest_completed(self, now: datetime | None = None) -> date:
        """The most recent trading day whose close data is available."""
        now = now or datetime.now(timezone.utc)
        today = now.date()
        if self.is_trading_day(today) and now.timetz() >= _COMPLETION_CUTOFF_UTC.replace(
            tzinfo=timezone.utc
        ):
            return today
        return self.prev_trading_day(today)

    def trading_days_between(self, start: date, end: date) -> int:
        """Number of trading days strictly after start, up to and including end."""
        return len([d for d in self.trading_days(start, end) if d > start])

    def schedule(self, start: date, end: date) -> pd.DataFrame:
        return self._cal.schedule(start_date=start, end_date=end)
