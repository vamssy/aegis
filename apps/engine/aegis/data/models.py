"""Typed data objects produced by the broker and consumed by agent tools."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel


class IndicatorPacket(BaseModel):
    """Deterministically computed technical indicators (FR-DATA-4).

    The LLM receives these values; it never sees raw series to "eyeball".
    """

    ticker: str
    as_of: date
    last_close: float
    ret_1d_pct: float
    ret_5d_pct: float
    ret_20d_pct: float
    sma_20: float
    sma_50: float
    sma_200: float | None  # None when history < 200 trading days
    ema_12: float
    ema_26: float
    rsi_14: float
    macd_line: float
    macd_signal: float
    macd_histogram: float
    bollinger_upper: float
    bollinger_mid: float
    bollinger_lower: float
    bollinger_pct_b: float  # 0 = at lower band, 1 = at upper band
    atr_14: float
    obv: float
    obv_20d_change_pct: float
    realized_vol_20d_pct: float  # annualized, in percent
    pct_from_52w_high: float  # negative = below the high
    pct_from_52w_low: float
    volume_zscore_20d: float


class VolumeProfile(BaseModel):
    ticker: str
    as_of: date
    avg_volume_20d: float
    volume_zscore_20d: float
    up_down_volume_ratio_20d: float  # volume on up days / volume on down days


class NewsItem(BaseModel):
    ticker: str
    headline: str
    source: str
    url: str
    published_at: datetime
    summary: str | None = None


class SentimentCounts(BaseModel):
    """Naive keyword-polarity counts over the lookback window. Methodology-page
    disclosure: this is a crude heuristic, not an NLP sentiment model."""

    ticker: str
    as_of: date
    lookback_days: int
    total: int
    positive: int
    negative: int
    neutral: int
    distinct_sources: int
    primary_source_count: int  # filings/company statements


class EarningsRecord(BaseModel):
    period: str  # e.g. "2026Q1"
    report_date: date
    eps_actual: float
    eps_estimate: float
    surprise_pct: float


class FundamentalsSnapshot(BaseModel):
    ticker: str
    as_of: date
    pe: float | None
    forward_pe: float | None
    revenue_growth_yoy_pct: float | None
    gross_margin_pct: float | None
    operating_margin_pct: float | None
    debt_to_equity: float | None
    fcf_yield_pct: float | None
    next_earnings_date: date | None
    source: str  # "fmp" | "finnhub" | "synthetic" — disclosed, FR-DATA-5 caveat


class PeerComparison(BaseModel):
    ticker: str
    sector: str
    peer_tickers: list[str]
    pe_vs_peer_median: float | None  # ratio: own PE / peer median PE
    revenue_growth_vs_peer_median_pct: float | None
    peer_median_pe: float | None


class MarketPacket(BaseModel):
    """The broker-prepared data bundle for one debate (FR-DEBATE-1 state input)."""

    ticker: str
    as_of: date
    reference_close: float
    indicators: IndicatorPacket
    volume_profile: VolumeProfile
    fundamentals: FundamentalsSnapshot
    earnings: list[EarningsRecord]
    peers: PeerComparison
    news: list[NewsItem]
    sentiment: SentimentCounts


class ShortlistEntry(BaseModel):
    """FR-DATA-7 receipts: why this ticker was debated."""

    ticker: str
    composite_z: float
    abs_return_1d_z: float
    volume_z: float
    news_volume_z: float
    extreme_52w_z: float
