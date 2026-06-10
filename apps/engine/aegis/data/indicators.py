"""Deterministic technical indicators (FR-DATA-4). Pure pandas, no TA library.

All functions take an OHLCV DataFrame indexed by date with columns
open/high/low/close/volume, ALREADY filtered to date <= as_of by the broker.
"""

from __future__ import annotations

import math
from datetime import date

import numpy as np
import pandas as pd

from aegis.data.models import IndicatorPacket, VolumeProfile

TRADING_DAYS_PER_YEAR = 252


def sma(close: pd.Series, n: int) -> float:
    return float(close.tail(n).mean())


def ema(close: pd.Series, n: int) -> pd.Series:
    return close.ewm(span=n, adjust=False).mean()


def rsi(close: pd.Series, n: int = 14) -> float:
    """Wilder's RSI."""
    delta = close.diff()
    gain = delta.clip(lower=0.0)
    loss = -delta.clip(upper=0.0)
    avg_gain = gain.ewm(alpha=1 / n, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1 / n, adjust=False).mean()
    last_gain = float(avg_gain.iloc[-1])
    last_loss = float(avg_loss.iloc[-1])
    if last_loss == 0:
        return 100.0
    rs = last_gain / last_loss
    return 100.0 - 100.0 / (1.0 + rs)


def macd(close: pd.Series) -> tuple[float, float, float]:
    line = ema(close, 12) - ema(close, 26)
    signal = line.ewm(span=9, adjust=False).mean()
    return float(line.iloc[-1]), float(signal.iloc[-1]), float(line.iloc[-1] - signal.iloc[-1])


def bollinger(close: pd.Series, n: int = 20, k: float = 2.0) -> tuple[float, float, float, float]:
    window = close.tail(n)
    mid = float(window.mean())
    sd = float(window.std(ddof=0))
    upper, lower = mid + k * sd, mid - k * sd
    last = float(close.iloc[-1])
    pct_b = 0.5 if upper == lower else (last - lower) / (upper - lower)
    return upper, mid, lower, pct_b


def atr(df: pd.DataFrame, n: int = 14) -> float:
    high, low, close = df["high"], df["low"], df["close"]
    prev_close = close.shift(1)
    tr = pd.concat(
        [high - low, (high - prev_close).abs(), (low - prev_close).abs()], axis=1
    ).max(axis=1)
    return float(tr.ewm(alpha=1 / n, adjust=False).mean().iloc[-1])


def obv(df: pd.DataFrame) -> pd.Series:
    direction = np.sign(df["close"].diff().fillna(0.0))
    return (direction * df["volume"]).cumsum()


def realized_vol_20d(close: pd.Series) -> float:
    """Annualized 20-day realized volatility, in percent."""
    rets = np.log(close / close.shift(1)).tail(20)
    return float(rets.std(ddof=0) * math.sqrt(TRADING_DAYS_PER_YEAR) * 100)


def volume_zscore(volume: pd.Series, n: int = 20) -> float:
    window = volume.tail(n + 1).iloc[:-1]  # baseline excludes today
    mu, sd = float(window.mean()), float(window.std(ddof=0))
    if sd == 0:
        return 0.0
    return (float(volume.iloc[-1]) - mu) / sd


def compute_indicator_packet(ticker: str, as_of: date, df: pd.DataFrame) -> IndicatorPacket:
    """df must be trading-day OHLCV filtered to <= as_of, oldest first, >= 60 rows."""
    if len(df) < 60:
        raise ValueError(f"need >= 60 rows of history for {ticker}, got {len(df)}")
    close = df["close"]
    last = float(close.iloc[-1])
    macd_line, macd_signal, macd_hist = macd(close)
    bb_u, bb_m, bb_l, pct_b = bollinger(close)
    obv_series = obv(df)
    obv_last = float(obv_series.iloc[-1])
    obv_20_ago = float(obv_series.iloc[-21]) if len(obv_series) >= 21 else float(obv_series.iloc[0])
    obv_base = max(abs(obv_20_ago), 1.0)
    year = df.tail(252)
    high_52w, low_52w = float(year["high"].max()), float(year["low"].min())

    def pct_ret(n: int) -> float:
        if len(close) <= n:
            return 0.0
        return (last / float(close.iloc[-1 - n]) - 1.0) * 100

    return IndicatorPacket(
        ticker=ticker,
        as_of=as_of,
        last_close=round(last, 4),
        ret_1d_pct=round(pct_ret(1), 4),
        ret_5d_pct=round(pct_ret(5), 4),
        ret_20d_pct=round(pct_ret(20), 4),
        sma_20=round(sma(close, 20), 4),
        sma_50=round(sma(close, 50), 4),
        sma_200=round(sma(close, 200), 4) if len(close) >= 200 else None,
        ema_12=round(float(ema(close, 12).iloc[-1]), 4),
        ema_26=round(float(ema(close, 26).iloc[-1]), 4),
        rsi_14=round(rsi(close), 2),
        macd_line=round(macd_line, 4),
        macd_signal=round(macd_signal, 4),
        macd_histogram=round(macd_hist, 4),
        bollinger_upper=round(bb_u, 4),
        bollinger_mid=round(bb_m, 4),
        bollinger_lower=round(bb_l, 4),
        bollinger_pct_b=round(pct_b, 4),
        atr_14=round(atr(df), 4),
        obv=round(obv_last, 0),
        obv_20d_change_pct=round((obv_last - obv_20_ago) / obv_base * 100, 2),
        realized_vol_20d_pct=round(realized_vol_20d(close), 2),
        pct_from_52w_high=round((last / high_52w - 1.0) * 100, 2),
        pct_from_52w_low=round((last / low_52w - 1.0) * 100, 2),
        volume_zscore_20d=round(volume_zscore(df["volume"]), 2),
    )


def compute_volume_profile(ticker: str, as_of: date, df: pd.DataFrame) -> VolumeProfile:
    tail = df.tail(21)
    up_mask = tail["close"].diff() > 0
    up_vol = float(tail.loc[up_mask, "volume"].sum())
    down_vol = float(tail.loc[~up_mask, "volume"].sum())
    return VolumeProfile(
        ticker=ticker,
        as_of=as_of,
        avg_volume_20d=round(float(df["volume"].tail(20).mean()), 0),
        volume_zscore_20d=round(volume_zscore(df["volume"]), 2),
        up_down_volume_ratio_20d=round(up_vol / down_vol, 3) if down_vol > 0 else 99.0,
    )
