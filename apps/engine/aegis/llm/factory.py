"""Provider selection: mock (default), anthropic, or nvidia / any
OpenAI-compatible endpoint (FR-AGENT-2)."""

from __future__ import annotations

from aegis.llm.base import LLMClient
from aegis.llm.mock import MockLLMClient
from aegis.settings import Settings, get_settings


def make_llm_client(settings: Settings) -> LLMClient:
    provider = settings.aegis_llm_provider
    if provider == "anthropic":
        if not settings.anthropic_api_key:
            raise ValueError("AEGIS_LLM_PROVIDER=anthropic but ANTHROPIC_API_KEY is not set")
        from aegis.llm.anthropic_client import AnthropicClient

        return AnthropicClient(settings.anthropic_api_key)
    if provider == "nvidia":
        if not settings.nvidia_api_key:
            raise ValueError("AEGIS_LLM_PROVIDER=nvidia but NVIDIA_API_KEY is not set")
        from aegis.llm.openai_compat import NVIDIA_BASE_URL, OpenAICompatibleClient

        return OpenAICompatibleClient(
            settings.nvidia_api_key,
            base_url=settings.aegis_llm_base_url or NVIDIA_BASE_URL,
        )
    return MockLLMClient()


def _models_block(budget_config: dict) -> dict:
    """The role→model map for the active provider (provider-specific block if present)."""
    provider = get_settings().aegis_llm_provider
    if provider == "nvidia":
        return budget_config.get("nvidia_models", budget_config.get("models", {}))
    return budget_config.get("models", {})


def model_for_stage(budget_config: dict, stage: str) -> str:
    models = _models_block(budget_config)
    if stage == "critique":
        return models.get("critic", "claude-opus-4-8")
    if stage in ("narrative", "reflect"):
        return models.get("narrative", "claude-haiku-4-5-20251001")
    return models.get("analyst", "claude-sonnet-4-6")


def temperature_for_stage(budget_config: dict, stage: str) -> float:
    return float(budget_config.get("temperatures", {}).get(stage, 0.3))
