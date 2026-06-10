"""The point-in-time DataBroker (FR-DATA-3) — the single most important
architectural rule in the codebase.

Every data access flows through a broker constructed with an `as_of` date. The
broker hard-filters all rows to date <= as_of and raises LookaheadViolationError
on any request beyond it. No agent or tool imports data libraries directly.

Indicators are computed INSIDE the broker on the already-filtered frame, so
"compute on full series, truncate later" leaks are structurally impossible.
"""

from __future__ import annotations

from datetime import date, timedelta

import pandas as pd

from aegis.core.calendar import TradingCalendar
from aegis.core.errors import DataUnavailableError, LookaheadViolationError
from aegis.data.cache import ParquetCache
from aegis.data.indicators import compute_indicator_packet, compute_volume_profile
from aegis.data.models import (
    EarningsRecord,
    FundamentalsSnapshot,
    IndicatorPacket,
    MarketPacket,
    NewsItem,
    PeerComparison,
    SentimentCounts,
    VolumeProfile,
)
from aegis.data.providers.base import FundamentalsProvider, NewsProvider, PriceProvider

_POSITIVE_WORDS = (
    "beat",
    "beats",
    "record",
    "raise",
    "raises",
    "strong",
    "buyback",
    "expand",
    "expands",
    "growth",
    "upgrade",
    "upgrades",
    "surge",
)
_NEGATIVE_WORDS = (
    "scrutiny",
    "disappoint",
    "disappoints",
    "downgrade",
    "downgrades",
    "loses",
    "disruption",
    "miss",
    "misses",
    "fall",
    "falls",
    "lawsuit",
    "probe",
    "recall",
)
_PRIMARY_SOURCES = ("company filing", "company statement", "sec", "press release")

# History fetched for indicators: ~2y of trading days (covers SMA-200 + 52w range)
_PRICE_LOOKBACK_CALENDAR_DAYS = 730


class ProviderBundle:
    def __init__(
        self,
        prices: PriceProvider,
        news: NewsProvider,
        fundamentals: FundamentalsProvider,
    ) -> None:
        self.prices = prices
        self.news = news
        self.fundamentals = fundamentals


class DataBroker:
    def __init__(
        self,
        as_of: date,
        cache: ParquetCache,
        providers: ProviderBundle,
        calendar: TradingCalendar | None = None,
        sector_map: dict[str, str] | None = None,
        *,
        offline: bool = False,
    ) -> None:
        self.as_of = as_of
        self._cache = cache
        self._providers = providers
        self._calendar = calendar or TradingCalendar()
        self._sector_map = sector_map or {}
        self._offline = offline

    # ---------- guard ----------

    def _guard(self, requested: date, context: str = "") -> None:
        if requested > self.as_of:
            raise LookaheadViolationError(requested, self.as_of, context)

    def _assert_filtered(self, df: pd.DataFrame, context: str) -> pd.DataFrame:
        """Belt-and-suspenders: verify the post-filter frame never exceeds as_of."""
        if not df.empty:
            max_date = df["date"].max().date()
            if max_date > self.as_of:  # pragma: no cover - structurally prevented
                raise LookaheadViolationError(max_date, self.as_of, context)
        return df

    # ---------- prices ----------

    def _full_price_frame(self, ticker: str) -> pd.DataFrame:
        """Cached unfiltered frame; network fetch only when needed and allowed."""
        df = self._cache.read(ticker, "prices")
        start = self.as_of - timedelta(days=_PRICE_LOOKBACK_CALENDAR_DAYS)
        needs_fetch = (
            df is None
            or df.empty
            or df["date"].max().date() < self.as_of
            or df["date"].min().date() > start
        )
        if needs_fetch:
            if self._offline:
                if df is None or df.empty:
                    raise DataUnavailableError(f"offline broker has no cached prices for {ticker}")
            else:
                fetched = self._providers.prices.fetch_prices(ticker, start, self.as_of)
                if df is not None and not df.empty:
                    merged = pd.concat([df, fetched], ignore_index=True)
                    merged = merged.drop_duplicates(subset="date", keep="last")
                    df = merged.sort_values("date").reset_index(drop=True)
                else:
                    df = fetched.sort_values("date").reset_index(drop=True)
                self._cache.write(ticker, "prices", df)
        assert df is not None
        return df

    def get_price_history(self, ticker: str, lookback_days: int = 400) -> pd.DataFrame:
        """Adjusted OHLCV, trading days, filtered to <= as_of, most recent `lookback_days` rows."""
        df = self._full_price_frame(ticker)
        filtered = df.loc[df["date"].dt.date <= self.as_of].tail(lookback_days)
        filtered = filtered.reset_index(drop=True)
        if filtered.empty:
            raise DataUnavailableError(f"no price history for {ticker} on/before {self.as_of}")
        return self._assert_filtered(filtered, f"price_history:{ticker}")

    def get_indicators(self, ticker: str) -> IndicatorPacket:
        df = self.get_price_history(ticker)
        return compute_indicator_packet(ticker, self.as_of, df.set_index("date"))

    def get_volume_profile(self, ticker: str) -> VolumeProfile:
        df = self.get_price_history(ticker)
        return compute_volume_profile(ticker, self.as_of, df.set_index("date"))

    def get_close(self, ticker: str, on: date) -> float | None:
        """Adjusted close on a specific trading day. Raises on any future request."""
        self._guard(on, f"get_close:{ticker}")
        df = self.get_price_history(ticker, lookback_days=2000)
        row = df.loc[df["date"].dt.date == on]
        if row.empty:
            return None
        return float(row["close"].iloc[-1])

    def reference_close(self, ticker: str) -> float:
        """Close on as_of (or the latest trading day before it)."""
        df = self.get_price_history(ticker)
        return float(df["close"].iloc[-1])

    # ---------- fundamentals ----------

    def get_fundamentals(self, ticker: str) -> FundamentalsSnapshot:
        return self._providers.fundamentals.fetch_fundamentals(ticker, self.as_of)

    def get_earnings_history(self, ticker: str) -> list[EarningsRecord]:
        records = self._providers.fundamentals.fetch_earnings_history(ticker, self.as_of)
        return [r for r in records if r.report_date <= self.as_of]

    def get_peer_comparison(self, ticker: str) -> PeerComparison:
        sector = self._sector_map.get(ticker, "unknown")
        peers = [t for t, s in self._sector_map.items() if s == sector and t != ticker][:5]
        peer_pes: list[float] = []
        peer_growth: list[float] = []
        for p in peers:
            try:
                snap = self.get_fundamentals(p)
            except DataUnavailableError:
                continue
            if snap.pe is not None:
                peer_pes.append(snap.pe)
            if snap.revenue_growth_yoy_pct is not None:
                peer_growth.append(snap.revenue_growth_yoy_pct)
        own = self.get_fundamentals(ticker)
        median_pe = float(pd.Series(peer_pes).median()) if peer_pes else None
        median_growth = float(pd.Series(peer_growth).median()) if peer_growth else None
        return PeerComparison(
            ticker=ticker,
            sector=sector,
            peer_tickers=peers,
            pe_vs_peer_median=(round(own.pe / median_pe, 3) if own.pe and median_pe else None),
            revenue_growth_vs_peer_median_pct=(
                round(own.revenue_growth_yoy_pct - median_growth, 2)
                if own.revenue_growth_yoy_pct is not None and median_growth is not None
                else None
            ),
            peer_median_pe=round(median_pe, 2) if median_pe else None,
        )

    # ---------- news ----------

    def get_company_news(self, ticker: str, lookback_days: int = 7) -> list[NewsItem]:
        start = self.as_of - timedelta(days=lookback_days)
        items = self._providers.news.fetch_news(ticker, start, self.as_of)
        # published_at <= as_of end-of-day (FR-DATA-6)
        return sorted(
            (i for i in items if i.published_at.date() <= self.as_of),
            key=lambda i: i.published_at,
            reverse=True,
        )

    def get_news_sentiment_counts(self, ticker: str, lookback_days: int = 7) -> SentimentCounts:
        items = self.get_company_news(ticker, lookback_days)
        pos = neg = neu = primary = 0
        for item in items:
            text = item.headline.lower()
            if any(w in text for w in _POSITIVE_WORDS):
                pos += 1
            elif any(w in text for w in _NEGATIVE_WORDS):
                neg += 1
            else:
                neu += 1
            if any(s in item.source.lower() for s in _PRIMARY_SOURCES):
                primary += 1
        return SentimentCounts(
            ticker=ticker,
            as_of=self.as_of,
            lookback_days=lookback_days,
            total=len(items),
            positive=pos,
            negative=neg,
            neutral=neu,
            distinct_sources=len({i.source for i in items}),
            primary_source_count=primary,
        )

    # ---------- packet ----------

    def get_market_packet(self, ticker: str) -> MarketPacket:
        return MarketPacket(
            ticker=ticker,
            as_of=self.as_of,
            reference_close=self.reference_close(ticker),
            indicators=self.get_indicators(ticker),
            volume_profile=self.get_volume_profile(ticker),
            fundamentals=self.get_fundamentals(ticker),
            earnings=self.get_earnings_history(ticker),
            peers=self.get_peer_comparison(ticker),
            news=self.get_company_news(ticker),
            sentiment=self.get_news_sentiment_counts(ticker),
        )


def prefetch_prices(
    cache: ParquetCache,
    provider: PriceProvider,
    tickers: list[str],
    start: date,
    end: date,
) -> None:
    """Replay prefetch: network happens once, then brokers run offline (FR-REPLAY-3)."""
    fetch_start = start - timedelta(days=_PRICE_LOOKBACK_CALENDAR_DAYS)
    for ticker in tickers:
        existing = cache.read(ticker, "prices")
        if existing is not None and not existing.empty:
            have_min = existing["date"].min().date()
            have_max = existing["date"].max().date()
            if have_min <= fetch_start and have_max >= end:
                continue
        fetched = provider.fetch_prices(ticker, fetch_start, end)
        if existing is not None and not existing.empty:
            merged = pd.concat([existing, fetched], ignore_index=True)
            merged = merged.drop_duplicates(subset="date", keep="last")
            fetched = merged.sort_values("date").reset_index(drop=True)
        cache.write(ticker, "prices", fetched)
