"""Hand-computed indicator tests (FR-DATA-4)."""

from datetime import date

import numpy as np
import pandas as pd
import pytest

from aegis.data.indicators import (
    bollinger,
    compute_indicator_packet,
    rsi,
    sma,
    volume_zscore,
)


def _ohlcv(closes: list[float], volumes: list[float] | None = None) -> pd.DataFrame:
    n = len(closes)
    c = np.asarray(closes, dtype=float)
    return pd.DataFrame(
        {
            "open": np.concatenate([[c[0]], c[:-1]]),
            "high": c * 1.01,
            "low": c * 0.99,
            "close": c,
            "volume": np.asarray(
                volumes if volumes is not None else [1_000_000.0] * n, dtype=float
            ),
        },
        index=pd.bdate_range("2025-01-01", periods=n),
    )


def test_sma_hand_computed() -> None:
    df = _ohlcv([1, 2, 3, 4, 5, 6, 7, 8, 9, 10])
    assert sma(df["close"], 5) == pytest.approx((6 + 7 + 8 + 9 + 10) / 5)


def test_rsi_all_gains_is_100() -> None:
    df = _ohlcv(list(np.linspace(100, 130, 40)))
    assert rsi(df["close"]) == pytest.approx(100.0)


def test_rsi_all_losses_near_zero() -> None:
    df = _ohlcv(list(np.linspace(130, 100, 40)))
    assert rsi(df["close"]) < 1.0


def test_rsi_midpoint_for_alternating() -> None:
    # symmetric +1/-1 alternation -> RSI near 50
    closes = [100.0]
    for i in range(60):
        closes.append(closes[-1] + (1 if i % 2 == 0 else -1))
    df = _ohlcv(closes)
    assert 40 < rsi(df["close"]) < 60


def test_bollinger_flat_series() -> None:
    df = _ohlcv([100.0] * 30)
    upper, mid, lower, pct_b = bollinger(df["close"])
    assert upper == mid == lower == pytest.approx(100.0)
    assert pct_b == 0.5  # degenerate band -> centered


def test_volume_zscore_spike() -> None:
    volumes = [1_000_000.0] * 30 + [3_000_000.0]
    df = _ohlcv([100.0] * 31, volumes)
    # baseline (last 20 excl today) has sd 0 -> guard returns 0? No: sd of constant=0 -> 0.0
    assert volume_zscore(df["volume"]) == 0.0
    # with variation in baseline:
    rng = np.random.default_rng(1)
    volumes2 = list(rng.normal(1_000_000, 50_000, 30)) + [2_000_000.0]
    df2 = _ohlcv([100.0] * 31, volumes2)
    assert volume_zscore(df2["volume"]) > 5


def test_packet_requires_60_rows() -> None:
    df = _ohlcv([100.0] * 59)
    with pytest.raises(ValueError):
        compute_indicator_packet("X", date(2025, 6, 1), df)


def test_packet_sma200_none_under_200_rows() -> None:
    df = _ohlcv(list(np.linspace(100, 120, 100)))
    packet = compute_indicator_packet("X", date(2025, 6, 1), df)
    assert packet.sma_200 is None
    assert packet.sma_20 > 0


def test_packet_52w_distances() -> None:
    closes = list(np.linspace(100, 200, 252))
    df = _ohlcv(closes)
    packet = compute_indicator_packet("X", date(2025, 12, 1), df)
    # at the top of its range: near the high, far from the low
    assert packet.pct_from_52w_high > -2.0
    assert packet.pct_from_52w_low > 90.0
