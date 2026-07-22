"""Central runtime settings. Everything else takes injected config."""

from __future__ import annotations

import functools
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "postgresql://aegis:aegis@localhost:5434/aegis"
    aegis_llm_provider: Literal["mock", "anthropic", "nvidia"] = "mock"
    anthropic_api_key: str | None = None
    nvidia_api_key: str | None = None
    # Optional override for any OpenAI-compatible endpoint (OpenRouter, Groq, vLLM…).
    # Defaults to NVIDIA's base URL when the provider is "nvidia".
    aegis_llm_base_url: str | None = None
    finnhub_api_key: str | None = None
    fmp_api_key: str | None = None
    aegis_embedder: Literal["hash", "fastembed"] = "hash"
    aegis_service_token: str = "change-me"

    aegis_config_dir: Path = REPO_ROOT / "config"
    aegis_prompts_dir: Path = REPO_ROOT / "prompts"
    aegis_migrations_dir: Path = REPO_ROOT / "db"
    aegis_cache_dir: Path = REPO_ROOT / "data" / "cache"

    langfuse_public_key: str | None = None
    langfuse_secret_key: str | None = None
    langfuse_host: str | None = None

    def load_yaml(self, name: str) -> dict[str, Any]:
        path = self.aegis_config_dir / name
        with path.open() as f:
            return yaml.safe_load(f)

    @property
    def universe_config(self) -> dict[str, Any]:
        return self.load_yaml("universe.yaml")

    @property
    def budget_config(self) -> dict[str, Any]:
        return self.load_yaml("budget.yaml")

    @property
    def scoring_config(self) -> dict[str, Any]:
        return self.load_yaml("scoring.yaml")

    @property
    def universe_tickers(self) -> list[str]:
        return [t["symbol"] for t in self.universe_config["tickers"]]

    @property
    def sector_map(self) -> dict[str, str]:
        return {t["symbol"]: t["sector"] for t in self.universe_config["tickers"]}

    @property
    def alias_map(self) -> dict[str, list[str]]:
        return {t["symbol"]: t.get("aliases", []) for t in self.universe_config["tickers"]}


@functools.lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
