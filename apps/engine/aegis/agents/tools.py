"""Agent tool registry (FR-AGENT-1): specialization enforced by capability,
not just prompt. Off-allowlist calls raise ToolAccessError."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from aegis.core.errors import ToolAccessError
from aegis.data.broker import DataBroker
from aegis.llm.base import ToolSpec

# FR-AGENT-1 allowlist table — data, with adversarial tests asserting it.
TOOL_ALLOWLIST: dict[str, tuple[str, ...]] = {
    "technical": (
        "get_price_history",
        "get_indicators",
        "get_volume_profile",
        "search_reflections",
    ),
    "fundamental": (
        "get_fundamentals",
        "get_earnings_history",
        "get_peer_comparison",
        "search_reflections",
    ),
    "sentiment": (
        "get_company_news",
        "get_news_sentiment_counts",
        "search_reflections",
    ),
}

_TICKER_SCHEMA = {
    "type": "object",
    "properties": {"ticker": {"type": "string"}},
    "required": ["ticker"],
}
_QUERY_SCHEMA = {
    "type": "object",
    "properties": {"query": {"type": "string", "description": "one-line setup description"}},
    "required": ["query"],
}

TOOL_DESCRIPTIONS: dict[str, tuple[str, dict[str, Any]]] = {
    "get_price_history": ("Recent daily closes and volumes (trading days).", _TICKER_SCHEMA),
    "get_indicators": ("Deterministically computed technical indicators.", _TICKER_SCHEMA),
    "get_volume_profile": ("Volume statistics over the last 20 trading days.", _TICKER_SCHEMA),
    "get_fundamentals": ("Valuation, growth, margins, balance-sheet snapshot.", _TICKER_SCHEMA),
    "get_earnings_history": ("Last 8 quarters of EPS actual vs estimate.", _TICKER_SCHEMA),
    "get_peer_comparison": ("Valuation and growth vs sector peers.", _TICKER_SCHEMA),
    "get_company_news": ("Company headlines from the last 7 days.", _TICKER_SCHEMA),
    "get_news_sentiment_counts": ("Headline counts by naive polarity.", _TICKER_SCHEMA),
    "search_reflections": (
        "Retrieve up to 3 of your own past post-mortems similar to this setup.",
        _QUERY_SCHEMA,
    ),
}

ReflectionSearchFn = Callable[[str, str], list[dict[str, Any]]]  # (agent_id, query) -> matches


@dataclass
class ToolContext:
    broker: DataBroker
    agent_id: str
    search_reflections: ReflectionSearchFn | None = None
    blind: Any = None  # BlindContext | None — pseudonymizes the agent-facing boundary


class ToolRegistry:
    def __init__(self, ctx: ToolContext) -> None:
        self._ctx = ctx

    def allowed(self) -> tuple[str, ...]:
        return TOOL_ALLOWLIST.get(self._ctx.agent_id, ())

    def specs(self) -> list[ToolSpec]:
        return [
            ToolSpec(
                name=name,
                description=TOOL_DESCRIPTIONS[name][0],
                input_schema=TOOL_DESCRIPTIONS[name][1],
            )
            for name in self.allowed()
        ]

    def execute(self, name: str, args: dict[str, Any]) -> Any:
        if name not in self.allowed():
            raise ToolAccessError(
                f"agent '{self._ctx.agent_id}' may not call '{name}' "
                f"(allowed: {sorted(self.allowed())})"
            )
        result = self._execute_real(name, args)
        if self._ctx.blind is not None:
            result = self._ctx.blind.scrub(result)
        return result

    def _execute_real(self, name: str, args: dict[str, Any]) -> Any:
        broker = self._ctx.broker
        ticker = args.get("ticker", "")
        if self._ctx.blind is not None and ticker:
            ticker = self._ctx.blind.real_ticker(ticker)
        if name == "get_price_history":
            df = broker.get_price_history(ticker).tail(30)
            return [
                {
                    "date": row["date"].date().isoformat(),
                    "close": round(float(row["close"]), 4),
                    "volume": int(row["volume"]),
                }
                for _, row in df.iterrows()
            ]
        if name == "get_indicators":
            return json.loads(broker.get_indicators(ticker).model_dump_json())
        if name == "get_volume_profile":
            return json.loads(broker.get_volume_profile(ticker).model_dump_json())
        if name == "get_fundamentals":
            return json.loads(broker.get_fundamentals(ticker).model_dump_json())
        if name == "get_earnings_history":
            return [json.loads(r.model_dump_json()) for r in broker.get_earnings_history(ticker)]
        if name == "get_peer_comparison":
            return json.loads(broker.get_peer_comparison(ticker).model_dump_json())
        if name == "get_company_news":
            return [
                json.loads(n.model_dump_json()) for n in broker.get_company_news(ticker)[:15]
            ]
        if name == "get_news_sentiment_counts":
            return json.loads(broker.get_news_sentiment_counts(ticker).model_dump_json())
        if name == "search_reflections":
            if self._ctx.search_reflections is None:
                return []
            return self._ctx.search_reflections(self._ctx.agent_id, args.get("query", ""))
        raise ToolAccessError(f"unknown tool '{name}'")  # pragma: no cover
