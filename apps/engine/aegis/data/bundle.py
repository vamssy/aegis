"""Provider bundle factory: synthetic by default, real providers when configured."""

from __future__ import annotations

from typing import Literal

from aegis.core.calendar import TradingCalendar
from aegis.data.broker import ProviderBundle
from aegis.data.providers.finnhub_news import FinnhubNewsProvider
from aegis.data.providers.fundamentals import (
    ChainedFundamentalsProvider,
    FinnhubFundamentalsProvider,
    FMPFundamentalsProvider,
)
from aegis.data.providers.synthetic import (
    SyntheticFundamentalsProvider,
    SyntheticNewsProvider,
    SyntheticPriceProvider,
)
from aegis.data.providers.yfinance_prices import YFinancePriceProvider
from aegis.settings import Settings

DataMode = Literal["synthetic", "real"]


def make_provider_bundle(
    settings: Settings,
    mode: DataMode,
    calendar: TradingCalendar | None = None,
) -> ProviderBundle:
    if mode == "synthetic":
        return ProviderBundle(
            prices=SyntheticPriceProvider(calendar),
            news=SyntheticNewsProvider(),
            fundamentals=SyntheticFundamentalsProvider(),
        )

    news = (
        FinnhubNewsProvider(settings.finnhub_api_key)
        if settings.finnhub_api_key
        else SyntheticNewsProvider()
    )
    chain: list[object] = []
    if settings.fmp_api_key:
        chain.append(FMPFundamentalsProvider(settings.fmp_api_key))
    if settings.finnhub_api_key:
        chain.append(FinnhubFundamentalsProvider(settings.finnhub_api_key))
    chain.append(SyntheticFundamentalsProvider())
    return ProviderBundle(
        prices=YFinancePriceProvider(),
        news=news,
        fundamentals=ChainedFundamentalsProvider(chain),
    )
