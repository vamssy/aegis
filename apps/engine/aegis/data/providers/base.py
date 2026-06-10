"""Provider protocols. All return raw data; the broker owns the as_of filter."""

from __future__ import annotations

from datetime import date
from typing import Protocol

import pandas as pd

from aegis.data.models import EarningsRecord, FundamentalsSnapshot, NewsItem


class PriceProvider(Protocol):
    name: str

    def fetch_prices(self, ticker: str, start: date, end: date) -> pd.DataFrame:
        """OHLCV (adjusted), columns: date, open, high, low, close, volume."""
        ...


class NewsProvider(Protocol):
    name: str

    def fetch_news(self, ticker: str, start: date, end: date) -> list[NewsItem]: ...


class FundamentalsProvider(Protocol):
    name: str

    def fetch_fundamentals(self, ticker: str, as_of: date) -> FundamentalsSnapshot: ...

    def fetch_earnings_history(self, ticker: str, as_of: date) -> list[EarningsRecord]: ...
