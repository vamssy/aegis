"""Fundamentals providers: FMP free tier with Finnhub fallback (FR-DATA-5).

Known limitation, disclosed in the methodology page: free fundamental APIs are
not truly point-in-time (they restate). The chain ends in the synthetic provider
so the Fundamental agent always has data.
"""

from __future__ import annotations

from datetime import date, datetime

import httpx

from aegis.core.errors import DataUnavailableError
from aegis.data.models import EarningsRecord, FundamentalsSnapshot
from aegis.data.providers.synthetic import SyntheticFundamentalsProvider

_FMP = "https://financialmodelingprep.com/api/v3"
_FINNHUB = "https://finnhub.io/api/v1"


class FMPFundamentalsProvider:
    name = "fmp"

    def __init__(self, api_key: str, timeout: float = 15.0) -> None:
        self._key = api_key
        self._timeout = timeout

    def fetch_fundamentals(self, ticker: str, as_of: date) -> FundamentalsSnapshot:
        try:
            ratios = httpx.get(
                f"{_FMP}/ratios-ttm/{ticker}", params={"apikey": self._key}, timeout=self._timeout
            )
            ratios.raise_for_status()
            growth = httpx.get(
                f"{_FMP}/financial-growth/{ticker}",
                params={"apikey": self._key, "limit": 1},
                timeout=self._timeout,
            )
            growth.raise_for_status()
        except httpx.HTTPError as exc:
            raise DataUnavailableError(f"fmp fundamentals failed for {ticker}: {exc}") from exc
        r = (ratios.json() or [{}])[0]
        g = (growth.json() or [{}])[0]

        def _pct(v: float | None) -> float | None:
            return round(v * 100, 2) if v is not None else None

        return FundamentalsSnapshot(
            ticker=ticker,
            as_of=as_of,
            pe=r.get("peRatioTTM"),
            forward_pe=None,
            revenue_growth_yoy_pct=_pct(g.get("revenueGrowth")),
            gross_margin_pct=_pct(r.get("grossProfitMarginTTM")),
            operating_margin_pct=_pct(r.get("operatingProfitMarginTTM")),
            debt_to_equity=r.get("debtEquityRatioTTM"),
            fcf_yield_pct=_pct(r.get("freeCashFlowPerShareTTM")),
            next_earnings_date=None,
            source="fmp",
        )

    def fetch_earnings_history(self, ticker: str, as_of: date) -> list[EarningsRecord]:
        try:
            resp = httpx.get(
                f"{_FMP}/historical/earning_calendar/{ticker}",
                params={"apikey": self._key, "limit": 12},
                timeout=self._timeout,
            )
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise DataUnavailableError(f"fmp earnings failed for {ticker}: {exc}") from exc
        records: list[EarningsRecord] = []
        for row in resp.json() or []:
            try:
                report_date = datetime.fromisoformat(row["date"]).date()
            except (KeyError, ValueError):
                continue
            eps, est = row.get("eps"), row.get("epsEstimated")
            if eps is None or est is None or report_date > as_of:
                continue
            q = (report_date.month - 1) // 3 + 1
            records.append(
                EarningsRecord(
                    period=f"{report_date.year}Q{q}",
                    report_date=report_date,
                    eps_actual=float(eps),
                    eps_estimate=float(est),
                    surprise_pct=round((float(eps) / float(est) - 1) * 100, 1) if est else 0.0,
                )
            )
        return records[:8]


class FinnhubFundamentalsProvider:
    name = "finnhub"

    def __init__(self, api_key: str, timeout: float = 15.0) -> None:
        self._key = api_key
        self._timeout = timeout

    def fetch_fundamentals(self, ticker: str, as_of: date) -> FundamentalsSnapshot:
        try:
            resp = httpx.get(
                f"{_FINNHUB}/stock/metric",
                params={"symbol": ticker, "metric": "all", "token": self._key},
                timeout=self._timeout,
            )
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise DataUnavailableError(f"finnhub metrics failed for {ticker}: {exc}") from exc
        m = resp.json().get("metric", {})
        return FundamentalsSnapshot(
            ticker=ticker,
            as_of=as_of,
            pe=m.get("peTTM"),
            forward_pe=None,
            revenue_growth_yoy_pct=m.get("revenueGrowthTTMYoy"),
            gross_margin_pct=m.get("grossMarginTTM"),
            operating_margin_pct=m.get("operatingMarginTTM"),
            debt_to_equity=m.get("totalDebt/totalEquityQuarterly"),
            fcf_yield_pct=m.get("currentEv/freeCashFlowTTM"),
            next_earnings_date=None,
            source="finnhub",
        )

    def fetch_earnings_history(self, ticker: str, as_of: date) -> list[EarningsRecord]:
        try:
            resp = httpx.get(
                f"{_FINNHUB}/stock/earnings",
                params={"symbol": ticker, "token": self._key},
                timeout=self._timeout,
            )
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise DataUnavailableError(f"finnhub earnings failed for {ticker}: {exc}") from exc
        records: list[EarningsRecord] = []
        for row in resp.json() or []:
            try:
                report_date = datetime.fromisoformat(str(row.get("period"))).date()
            except (TypeError, ValueError):
                continue
            eps, est = row.get("actual"), row.get("estimate")
            if eps is None or est is None or report_date > as_of:
                continue
            records.append(
                EarningsRecord(
                    period=f"{report_date.year}Q{(report_date.month - 1) // 3 + 1}",
                    report_date=report_date,
                    eps_actual=float(eps),
                    eps_estimate=float(est),
                    surprise_pct=round((float(eps) / float(est) - 1) * 100, 1) if est else 0.0,
                )
            )
        return records[:8]


class ChainedFundamentalsProvider:
    """Try each provider in order; the synthetic tail never fails (FR-DATA-5)."""

    name = "chained"

    def __init__(self, chain: list[object]) -> None:
        self._chain = chain or [SyntheticFundamentalsProvider()]

    def fetch_fundamentals(self, ticker: str, as_of: date) -> FundamentalsSnapshot:
        last_err: Exception | None = None
        for provider in self._chain:
            try:
                return provider.fetch_fundamentals(ticker, as_of)  # type: ignore[attr-defined]
            except DataUnavailableError as exc:
                last_err = exc
        raise DataUnavailableError(f"all fundamentals providers failed for {ticker}: {last_err}")

    def fetch_earnings_history(self, ticker: str, as_of: date) -> list[EarningsRecord]:
        last_err: Exception | None = None
        for provider in self._chain:
            try:
                return provider.fetch_earnings_history(ticker, as_of)  # type: ignore[attr-defined]
            except DataUnavailableError as exc:
                last_err = exc
        raise DataUnavailableError(f"all earnings providers failed for {ticker}: {last_err}")
