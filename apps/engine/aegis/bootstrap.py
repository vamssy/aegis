"""Shared wiring for the CLI and API: settings → db, repos, providers, llm."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from aegis.agents.prompts import PromptVersion
from aegis.core.calendar import TradingCalendar
from aegis.data.broker import ProviderBundle
from aegis.data.bundle import DataMode, make_provider_bundle
from aegis.data.cache import ParquetCache
from aegis.debate.session import load_all_prompts
from aegis.ledger.db import Db
from aegis.ledger.repos import Repos
from aegis.llm.base import LLMClient
from aegis.llm.factory import make_llm_client
from aegis.obs.tracing import maybe_traced
from aegis.reflect.embedder import Embedder, make_embedder
from aegis.settings import Settings, get_settings


@dataclass
class App:
    settings: Settings
    db: Db
    repos: Repos
    calendar: TradingCalendar
    cache: ParquetCache
    llm: LLMClient
    embedder: Embedder
    prompts: dict[str, PromptVersion]

    @property
    def budget_config(self) -> dict[str, Any]:
        return self.settings.budget_config

    @property
    def scoring_config(self) -> dict[str, Any]:
        return self.settings.scoring_config

    @property
    def universe(self) -> list[str]:
        return self.settings.universe_tickers

    @property
    def sector_map(self) -> dict[str, str]:
        return self.settings.sector_map

    def bundle(self, data_mode: DataMode) -> ProviderBundle:
        return make_provider_bundle(self.settings, data_mode, self.calendar)

    def close(self) -> None:
        self.db.close()


def build_app(settings: Settings | None = None) -> App:
    settings = settings or get_settings()
    db = Db(settings.database_url)
    return App(
        settings=settings,
        db=db,
        repos=Repos(db),
        calendar=TradingCalendar(),
        cache=ParquetCache(settings.aegis_cache_dir),
        llm=maybe_traced(make_llm_client(settings), settings),
        embedder=make_embedder(settings.aegis_embedder),
        prompts=load_all_prompts(settings.aegis_prompts_dir),
    )
