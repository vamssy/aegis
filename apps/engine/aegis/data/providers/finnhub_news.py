"""Finnhub company-news provider (FR-DATA-6). Free tier: 60 calls/min."""

from __future__ import annotations

from datetime import date, datetime, timezone

import httpx

from aegis.core.errors import DataUnavailableError
from aegis.data.models import NewsItem

_BASE = "https://finnhub.io/api/v1"


class FinnhubNewsProvider:
    name = "finnhub"

    def __init__(self, api_key: str, timeout: float = 15.0) -> None:
        self._key = api_key
        self._timeout = timeout

    def fetch_news(self, ticker: str, start: date, end: date) -> list[NewsItem]:
        try:
            resp = httpx.get(
                f"{_BASE}/company-news",
                params={
                    "symbol": ticker,
                    "from": start.isoformat(),
                    "to": end.isoformat(),
                    "token": self._key,
                },
                timeout=self._timeout,
            )
            resp.raise_for_status()
        except httpx.HTTPError as exc:
            raise DataUnavailableError(f"finnhub news failed for {ticker}: {exc}") from exc
        items: list[NewsItem] = []
        for row in resp.json():
            ts = row.get("datetime")
            if not ts:
                continue
            items.append(
                NewsItem(
                    ticker=ticker,
                    headline=row.get("headline", ""),
                    source=row.get("source", "finnhub"),
                    url=row.get("url", ""),
                    published_at=datetime.fromtimestamp(int(ts), tz=timezone.utc),
                    summary=row.get("summary") or None,
                )
            )
        return items
