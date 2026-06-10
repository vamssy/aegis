"""Synthetic deterministic providers: realistic-shaped data with zero network.

Used by tests, CI, the seeded demo (UC7) and any run without API keys. All values
derive from sha256 of (ticker, ...) so identical runs produce identical data on
any machine, on any day. Clearly labeled source="synthetic" everywhere.
"""

from __future__ import annotations

import hashlib
from datetime import UTC, date, datetime, time, timedelta

import numpy as np
import pandas as pd

from aegis.core.calendar import TradingCalendar
from aegis.data.models import EarningsRecord, FundamentalsSnapshot, NewsItem

# Fixed generation range: independent of the wall clock, so caches never shift.
GEN_START = date(2019, 1, 2)
GEN_END = date(2027, 12, 31)


def _seed(*parts: object) -> int:
    digest = hashlib.sha256("|".join(str(p) for p in parts).encode()).digest()
    return int.from_bytes(digest[:8], "big")


class SyntheticPriceProvider:
    """Geometric random walk per ticker with hash-seeded drift/vol and volume spikes."""

    name = "synthetic"

    def __init__(self, calendar: TradingCalendar | None = None) -> None:
        self._calendar = calendar or TradingCalendar()
        self._cache: dict[str, pd.DataFrame] = {}

    def _generate(self, ticker: str) -> pd.DataFrame:
        if ticker in self._cache:
            return self._cache[ticker]
        rng = np.random.default_rng(_seed("prices", ticker))
        days = self._calendar.trading_days(GEN_START, GEN_END)
        n = len(days)
        start_price = 40.0 + (_seed("p0", ticker) % 460)
        drift = 0.0001 + (_seed("mu", ticker) % 50) / 100_000  # 0.01–0.06% daily
        vol = 0.010 + (_seed("sg", ticker) % 20) / 1000  # 1.0–3.0% daily
        rets = rng.normal(drift, vol, n)
        # occasional regime shocks so vol regimes exist for reflections to key on
        shocks = rng.random(n) < 0.01
        rets[shocks] += rng.normal(0, 4 * vol, int(shocks.sum()))
        close = start_price * np.exp(np.cumsum(rets))
        spread = np.abs(rng.normal(0, vol, n)) + vol / 2
        high = close * (1 + spread)
        low = close * (1 - spread)
        open_ = np.concatenate([[start_price], close[:-1]]) * (1 + rng.normal(0, vol / 3, n))
        base_volume = 1e6 * (1 + _seed("vol", ticker) % 50)
        volume = rng.lognormal(0, 0.4, n) * base_volume
        volume[shocks] *= rng.uniform(2, 5, int(shocks.sum()))
        df = pd.DataFrame(
            {
                "date": pd.to_datetime(days),
                "open": np.round(open_, 4),
                "high": np.round(np.maximum.reduce([high, close, open_]), 4),
                "low": np.round(np.minimum.reduce([low, close, open_]), 4),
                "close": np.round(close, 4),
                "volume": volume.astype("int64"),
            }
        )
        self._cache[ticker] = df
        return df

    def fetch_prices(self, ticker: str, start: date, end: date) -> pd.DataFrame:
        df = self._generate(ticker)
        mask = (df["date"].dt.date >= start) & (df["date"].dt.date <= end)
        return df.loc[mask].reset_index(drop=True)


_POSITIVE_TEMPLATES = [
    ("{name} beats quarterly revenue expectations", "Reuters", False),
    ("{name} announces expanded buyback program", "Company statement", True),
    ("Analysts raise price targets on {name} after strong guidance", "MarketWatch", False),
    ("{name} unveils new product line to strong early demand", "Bloomberg", False),
    ("{name} reports record segment growth", "Company filing", True),
]
_NEGATIVE_TEMPLATES = [
    ("{name} faces regulatory scrutiny over business practices", "Reuters", False),
    ("{name} guidance disappoints as costs rise", "Bloomberg", False),
    ("Analyst downgrades {name} citing valuation concerns", "MarketWatch", False),
    ("{name} loses key contract to competitor", "WSJ", False),
    ("{name} discloses supply chain disruption", "Company filing", True),
]
_NEUTRAL_TEMPLATES = [
    ("{name} schedules investor day", "Company statement", True),
    ("What {name}'s latest move means for the sector", "Seeking Alpha", False),
    ("{name} in focus as sector rotates", "Yahoo Finance", False),
    ("{name} executive speaks at industry conference", "CNBC", False),
]


class SyntheticNewsProvider:
    name = "synthetic"

    def fetch_news(self, ticker: str, start: date, end: date) -> list[NewsItem]:
        items: list[NewsItem] = []
        day = start
        while day <= end:
            day_seed = _seed("news", ticker, day.isoformat())
            rng = np.random.default_rng(day_seed)
            count = int(rng.poisson(1.2))
            if day_seed % 17 == 0:  # news-burst days
                count += int(rng.integers(3, 8))
            for k in range(count):
                roll = rng.random()
                if roll < 0.35:
                    pool = _POSITIVE_TEMPLATES
                elif roll < 0.65:
                    pool = _NEGATIVE_TEMPLATES
                else:
                    pool = _NEUTRAL_TEMPLATES
                template, source, _primary = pool[int(rng.integers(0, len(pool)))]
                published = datetime.combine(
                    day,
                    time(11 + int(rng.integers(0, 8)), int(rng.integers(0, 60))),
                    tzinfo=UTC,
                )
                items.append(
                    NewsItem(
                        ticker=ticker,
                        headline=template.format(name=ticker),
                        source=source,
                        url=f"https://news.example/{ticker.lower()}/{day.isoformat()}/{k}",
                        published_at=published,
                    )
                )
            day += timedelta(days=1)
        return items


class SyntheticFundamentalsProvider:
    name = "synthetic"

    def fetch_fundamentals(self, ticker: str, as_of: date) -> FundamentalsSnapshot:
        quarter = (as_of.year - 2019) * 4 + (as_of.month - 1) // 3
        rng = np.random.default_rng(_seed("fund", ticker, quarter))
        base_pe = 12 + (_seed("pe", ticker) % 28)
        pe = round(base_pe * (1 + rng.normal(0, 0.08)), 1)
        return FundamentalsSnapshot(
            ticker=ticker,
            as_of=as_of,
            pe=pe,
            forward_pe=round(pe * (0.85 + rng.random() * 0.2), 1),
            revenue_growth_yoy_pct=round(float(rng.normal(8, 6)), 1),
            gross_margin_pct=round(30 + (_seed("gm", ticker) % 40) + float(rng.normal(0, 1)), 1),
            operating_margin_pct=round(
                10 + (_seed("om", ticker) % 25) + float(rng.normal(0, 1)), 1
            ),
            debt_to_equity=round(0.2 + (_seed("de", ticker) % 150) / 100, 2),
            fcf_yield_pct=round(2 + (_seed("fcf", ticker) % 5) + float(rng.normal(0, 0.5)), 2),
            next_earnings_date=self._next_earnings(ticker, as_of),
            source="synthetic",
        )

    def _next_earnings(self, ticker: str, as_of: date) -> date:
        offset = _seed("ed", ticker) % 90
        anchor = date(2019, 1, 15) + timedelta(days=offset)
        d = anchor
        while d <= as_of:
            d += timedelta(days=91)
        return d

    def fetch_earnings_history(self, ticker: str, as_of: date) -> list[EarningsRecord]:
        records: list[EarningsRecord] = []
        report = self._next_earnings(ticker, as_of)
        for back in range(1, 9):  # 8 most recent reported quarters
            report_date = report - timedelta(days=91 * back)
            if report_date > as_of:
                continue
            q = (report_date.month - 1) // 3 + 1
            rng = np.random.default_rng(_seed("eps", ticker, report_date.isoformat()))
            estimate = round(1.0 + (_seed("epsbase", ticker) % 40) / 10 + back * -0.05, 2)
            surprise = float(rng.normal(2.0, 6.0))
            actual = round(estimate * (1 + surprise / 100), 2)
            records.append(
                EarningsRecord(
                    period=f"{report_date.year}Q{q}",
                    report_date=report_date,
                    eps_actual=actual,
                    eps_estimate=estimate,
                    surprise_pct=round(surprise, 1),
                )
            )
        return records
