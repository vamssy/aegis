"""Parquet cache (FR-DATA-2). One file per (ticker, dataset) with row-level dates;
the broker applies the as_of filter at read time, so replays are deterministic
and rate-limit safe."""

from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd


class ParquetCache:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, ticker: str, dataset: str) -> Path:
        return self.root / dataset / f"{ticker}.parquet"

    def read(self, ticker: str, dataset: str) -> pd.DataFrame | None:
        path = self._path(ticker, dataset)
        if not path.exists():
            return None
        return pd.read_parquet(path)

    def write(self, ticker: str, dataset: str, df: pd.DataFrame) -> None:
        path = self._path(ticker, dataset)
        path.parent.mkdir(parents=True, exist_ok=True)
        df.to_parquet(path)

    def coverage(
        self, ticker: str, dataset: str, date_col: str = "date"
    ) -> tuple[date, date] | None:
        df = self.read(ticker, dataset)
        if df is None or df.empty:
            return None
        if date_col in df.columns:
            series = pd.to_datetime(df[date_col])
        else:
            series = pd.to_datetime(df.index.to_series())
        return series.min().date(), series.max().date()
