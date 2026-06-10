"""Cost tracking and caps (FR-DEBATE-6, FR-OPS-4)."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from aegis.core.errors import BudgetExceededError
from aegis.llm.base import LLMCallMeta, TokenUsage


@dataclass
class BudgetLimits:
    max_llm_calls_per_debate: int = 30
    per_session_usd_cap: float = 1.50
    monthly_usd_cap: float = 40.0

    @classmethod
    def from_config(cls, budget_config: dict[str, Any]) -> BudgetLimits:
        limits = budget_config.get("limits", {})
        return cls(
            max_llm_calls_per_debate=limits.get("max_llm_calls_per_debate", 30),
            per_session_usd_cap=limits.get("per_session_usd_cap", 1.50),
            monthly_usd_cap=limits.get("monthly_usd_cap", 40.0),
        )


@dataclass
class CostTracker:
    """One per session; shared across all of its debates."""

    pricing: dict[str, dict[str, float]]
    limits: BudgetLimits
    month_to_date_usd: Callable[[], float] | None = None  # reads `runs` in live mode
    calls_per_debate: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    session_cost_usd: float = 0.0
    tokens_in: int = 0
    tokens_out: int = 0
    _monthly_checked: bool = field(default=False, repr=False)

    def check_monthly_cap(self) -> None:
        """FR-OPS-4: called once before a session starts."""
        if self.month_to_date_usd is None:
            return
        spent = self.month_to_date_usd()
        if spent >= self.limits.monthly_usd_cap:
            raise BudgetExceededError(
                f"monthly cap breached: ${spent:.2f} >= ${self.limits.monthly_usd_cap:.2f}"
            )

    def check_and_reserve(self, meta: LLMCallMeta) -> None:
        """Called before every LLM call."""
        key = meta.debate_key or meta.ticker
        if self.calls_per_debate[key] >= self.limits.max_llm_calls_per_debate:
            raise BudgetExceededError(
                f"debate {key}: max {self.limits.max_llm_calls_per_debate} LLM calls reached"
            )
        if self.session_cost_usd >= self.limits.per_session_usd_cap:
            raise BudgetExceededError(
                f"session cost ${self.session_cost_usd:.4f} reached cap "
                f"${self.limits.per_session_usd_cap:.2f}"
            )
        self.calls_per_debate[key] += 1

    def record(self, model: str, usage: TokenUsage) -> None:
        prices = self.pricing.get(model, {"input": 0.0, "output": 0.0})
        cost = (
            usage.input_tokens * prices["input"] + usage.output_tokens * prices["output"]
        ) / 1_000_000
        self.session_cost_usd += cost
        self.tokens_in += usage.input_tokens
        self.tokens_out += usage.output_tokens
