"""Adversarial lookahead suite (FR-CONTAM-1): every attempt to read data beyond
as_of must raise LookaheadViolationError or return nothing newer than as_of."""

from datetime import date, timedelta
from pathlib import Path

import pytest

from aegis.core.calendar import TradingCalendar
from aegis.core.errors import LookaheadViolationError
from aegis.data.broker import DataBroker, ProviderBundle
from aegis.data.cache import ParquetCache
from aegis.data.providers.synthetic import (
    SyntheticFundamentalsProvider,
    SyntheticNewsProvider,
    SyntheticPriceProvider,
)

AS_OF = date(2026, 3, 12)  # a Thursday, regular trading day


@pytest.fixture(scope="module")
def calendar() -> TradingCalendar:
    return TradingCalendar()


@pytest.fixture()
def broker(tmp_path: Path, calendar: TradingCalendar) -> DataBroker:
    return DataBroker(
        as_of=AS_OF,
        cache=ParquetCache(tmp_path),
        providers=ProviderBundle(
            prices=SyntheticPriceProvider(calendar),
            news=SyntheticNewsProvider(),
            fundamentals=SyntheticFundamentalsProvider(),
        ),
        calendar=calendar,
        sector_map={"AAPL": "technology", "MSFT": "technology", "NVDA": "technology"},
    )


def test_get_close_future_raises(broker: DataBroker) -> None:
    with pytest.raises(LookaheadViolationError):
        broker.get_close("AAPL", AS_OF + timedelta(days=1))


def test_get_close_far_future_raises(broker: DataBroker) -> None:
    with pytest.raises(LookaheadViolationError):
        broker.get_close("AAPL", AS_OF + timedelta(days=300))


def test_price_history_never_exceeds_as_of(broker: DataBroker) -> None:
    df = broker.get_price_history("AAPL", lookback_days=5000)
    assert df["date"].max().date() <= AS_OF


def test_news_never_exceeds_as_of(broker: DataBroker) -> None:
    items = broker.get_company_news("AAPL", lookback_days=30)
    assert items, "synthetic news should exist"
    assert all(i.published_at.date() <= AS_OF for i in items)


def test_earnings_history_never_exceeds_as_of(broker: DataBroker) -> None:
    records = broker.get_earnings_history("AAPL")
    assert all(r.report_date <= AS_OF for r in records)


def test_indicators_identical_with_and_without_future_rows(
    tmp_path: Path, calendar: TradingCalendar
) -> None:
    """The classic leak: indicator values must not change when the cache contains
    data beyond as_of (computed post-filter inside the broker)."""
    provider = SyntheticPriceProvider(calendar)
    bundle = ProviderBundle(
        prices=provider,
        news=SyntheticNewsProvider(),
        fundamentals=SyntheticFundamentalsProvider(),
    )

    # Broker A: cache populated only up to as_of
    cache_a = ParquetCache(tmp_path / "a")
    broker_a = DataBroker(AS_OF, cache_a, bundle, calendar)
    ind_a = broker_a.get_indicators("NVDA")

    # Broker B: cache pre-populated far beyond as_of (as a later replay day would)
    cache_b = ParquetCache(tmp_path / "b")
    future_frame = provider.fetch_prices(
        "NVDA", AS_OF - timedelta(days=900), AS_OF + timedelta(days=200)
    )
    cache_b.write("NVDA", "prices", future_frame)
    broker_b = DataBroker(AS_OF, cache_b, bundle, calendar, offline=True)
    ind_b = broker_b.get_indicators("NVDA")

    assert ind_a == ind_b


def test_reference_close_is_as_of_close(broker: DataBroker, calendar: TradingCalendar) -> None:
    ref = broker.reference_close("MSFT")
    close = broker.get_close("MSFT", AS_OF)
    assert close is not None
    assert ref == pytest.approx(close)


def test_offline_broker_with_empty_cache_fails_loud(
    tmp_path: Path, calendar: TradingCalendar
) -> None:
    from aegis.core.errors import DataUnavailableError

    broker = DataBroker(
        AS_OF,
        ParquetCache(tmp_path / "empty"),
        ProviderBundle(
            prices=SyntheticPriceProvider(calendar),
            news=SyntheticNewsProvider(),
            fundamentals=SyntheticFundamentalsProvider(),
        ),
        calendar,
        offline=True,
    )
    with pytest.raises(DataUnavailableError):
        broker.get_price_history("AAPL")


def test_synthetic_determinism(tmp_path: Path, calendar: TradingCalendar) -> None:
    """Two fresh providers produce byte-identical data (FR-REPLAY-3)."""
    a = SyntheticPriceProvider(calendar).fetch_prices("TSLA", date(2025, 1, 1), date(2025, 6, 1))
    b = SyntheticPriceProvider(calendar).fetch_prices("TSLA", date(2025, 1, 1), date(2025, 6, 1))
    assert a.equals(b)
