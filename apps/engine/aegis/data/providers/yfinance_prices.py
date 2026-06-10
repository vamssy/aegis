"""yfinance price provider (FR-DATA-2). Adjusted OHLCV daily bars."""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd

from aegis.core.errors import DataUnavailableError


class YFinancePriceProvider:
    name = "yfinance"

    def fetch_prices(self, ticker: str, start: date, end: date) -> pd.DataFrame:
        import yfinance as yf

        raw = yf.download(
            ticker,
            start=start.isoformat(),
            end=(end + timedelta(days=1)).isoformat(),  # yfinance end is exclusive
            auto_adjust=True,
            progress=False,
        )
        if raw is None or raw.empty:
            raise DataUnavailableError(f"yfinance returned no data for {ticker}")
        if isinstance(raw.columns, pd.MultiIndex):
            raw.columns = raw.columns.get_level_values(0)
        df = raw.reset_index()
        df.columns = [str(c).lower() for c in df.columns]
        df = df.rename(columns={"adj close": "close"})
        keep = ["date", "open", "high", "low", "close", "volume"]
        missing = [c for c in keep if c not in df.columns]
        if missing:
            raise DataUnavailableError(f"yfinance missing columns {missing} for {ticker}")
        df = df[keep].copy()
        df["date"] = pd.to_datetime(df["date"]).dt.tz_localize(None)
        return df
