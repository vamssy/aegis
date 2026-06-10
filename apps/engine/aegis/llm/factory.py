"""Provider selection: mock by default, anthropic when configured (FR-AGENT-2)."""

from __future__ import annotations

from aegis.llm.base import LLMClient
from aegis.llm.mock import MockLLMClient
from aegis.settings import Settings


def make_llm_client(settings: Settings) -> LLMClient:
    if settings.aegis_llm_provider == "anthropic":
        if not settings.anthropic_api_key:
            raise ValueError(
                "AEGIS_LLM_PROVIDER=anthropic but ANTHROPIC_API_KEY is not set"
            )
        from aegis.llm.anthropic_client import AnthropicClient

        return AnthropicClient(settings.anthropic_api_key)
    return MockLLMClient()


def model_for_stage(budget_config: dict, stage: str) -> str:
    models = budget_config.get("models", {})
    if stage == "critique":
        return models.get("critic", "claude-opus-4-8")
    if stage in ("narrative", "reflect"):
        return models.get("narrative", "claude-haiku-4-5-20251001")
    return models.get("analyst", "claude-sonnet-4-6")


def temperature_for_stage(budget_config: dict, stage: str) -> float:
    return float(budget_config.get("temperatures", {}).get(stage, 0.3))
