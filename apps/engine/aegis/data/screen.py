"""Deterministic ticker shortlisting (FR-DATA-7). Code, not LLM; logged for
reproducibility into sessions.shortlist."""

from __future__ import annotations

import numpy as np

from aegis.core.errors import DataUnavailableError
from aegis.data.broker import DataBroker
from aegis.data.models import ShortlistEntry


def _zscores(values: list[float]) -> list[float]:
    arr = np.asarray(values, dtype=float)
    sd = arr.std()
    if sd == 0:
        return [0.0] * len(values)
    return list((arr - arr.mean()) / sd)


def shortlist(
    universe: list[str],
    broker: DataBroker,
    k: int = 5,
    weights: dict[str, float] | None = None,
) -> list[ShortlistEntry]:
    """Top-K by composite z-score of |1d return|, volume z, news volume, and
    proximity to 52-week extremes."""
    w = {
        "abs_return_1d": 1.0,
        "volume_zscore": 1.0,
        "news_volume": 1.0,
        "extreme_52w_proximity": 1.0,
    } | (weights or {})

    tickers: list[str] = []
    abs_ret: list[float] = []
    vol_z: list[float] = []
    news_n: list[float] = []
    extreme: list[float] = []
    for ticker in universe:
        try:
            ind = broker.get_indicators(ticker)
            news = broker.get_news_sentiment_counts(ticker)
        except DataUnavailableError:
            continue
        tickers.append(ticker)
        abs_ret.append(abs(ind.ret_1d_pct))
        vol_z.append(ind.volume_zscore_20d)
        news_n.append(float(news.total))
        # proximity to either extreme: max of (closeness to high, closeness to low)
        extreme.append(max(-abs(ind.pct_from_52w_high), -abs(ind.pct_from_52w_low)))

    if not tickers:
        raise DataUnavailableError("screen found no usable tickers")

    z_ret = _zscores(abs_ret)
    z_vol = _zscores(vol_z)
    z_news = _zscores(news_n)
    z_ext = _zscores(extreme)

    entries = [
        ShortlistEntry(
            ticker=t,
            composite_z=round(
                w["abs_return_1d"] * z_ret[i]
                + w["volume_zscore"] * z_vol[i]
                + w["news_volume"] * z_news[i]
                + w["extreme_52w_proximity"] * z_ext[i],
                4,
            ),
            abs_return_1d_z=round(z_ret[i], 4),
            volume_z=round(z_vol[i], 4),
            news_volume_z=round(z_news[i], 4),
            extreme_52w_z=round(z_ext[i], 4),
        )
        for i, t in enumerate(tickers)
    ]
    entries.sort(key=lambda e: (-e.composite_z, e.ticker))
    return entries[:k]
