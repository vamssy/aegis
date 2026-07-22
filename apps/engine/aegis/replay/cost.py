"""Replay cost projection (FR-REPLAY-4): printed before starting; runs above
the threshold require --confirm. Mock provider projects $0 and skips the gate."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

# Priors when no measured averages exist yet (tokens per debate, all stages)
DEFAULT_TOKENS_IN_PER_DEBATE = 30_000
DEFAULT_TOKENS_OUT_PER_DEBATE = 8_000


@dataclass(frozen=True)
class CostProjection:
    days: int
    debates_per_day: int
    est_tokens_in: int
    est_tokens_out: int
    est_usd: float
    provider: str

    @property
    def requires_confirmation(self) -> bool:
        return self.est_usd > 0

    def summary(self) -> str:
        if self.est_usd == 0:
            return (
                f"{self.days} days × {self.debates_per_day} debates — "
                f"$0.00 ({self.provider} provider)"
            )
        return (
            f"{self.days} days × {self.debates_per_day} debates ≈ "
            f"{self.est_tokens_in / 1e6:.1f}M in / {self.est_tokens_out / 1e6:.1f}M out tokens "
            f"≈ ${self.est_usd:.2f}"
        )


def project(
    n_days: int,
    debates_per_day: int,
    budget_config: dict[str, Any],
    provider: str,
    measured_tokens: tuple[int, int] | None = None,
) -> CostProjection:
    # Only paid providers project a non-zero cost; mock and NVIDIA free tier are $0.
    if provider != "anthropic":
        return CostProjection(n_days, debates_per_day, 0, 0, 0.0, provider)
    tokens_in_per, tokens_out_per = measured_tokens or (
        DEFAULT_TOKENS_IN_PER_DEBATE,
        DEFAULT_TOKENS_OUT_PER_DEBATE,
    )
    model = budget_config.get("models", {}).get("analyst", "claude-sonnet-4-6")
    prices = budget_config.get("pricing", {}).get(model, {"input": 3.0, "output": 15.0})
    total_in = n_days * debates_per_day * tokens_in_per
    total_out = n_days * debates_per_day * tokens_out_per
    usd = (total_in * prices["input"] + total_out * prices["output"]) / 1_000_000
    return CostProjection(n_days, debates_per_day, total_in, total_out, round(usd, 2), provider)
