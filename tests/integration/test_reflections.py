"""Reflection memory end-to-end (FR-IMPROVE-2, FR-AGENT-4): a replay with the
reflection hook writes post-mortems, and later proposals retrieve and cite them
via reflections_used."""

from datetime import date
from pathlib import Path

import pytest
from tests.conftest import REPO_ROOT, requires_db

from aegis.core.calendar import TradingCalendar
from aegis.data.broker import ProviderBundle
from aegis.data.cache import ParquetCache
from aegis.data.providers.synthetic import (
    SyntheticFundamentalsProvider,
    SyntheticNewsProvider,
    SyntheticPriceProvider,
)
from aegis.debate.session import load_all_prompts
from aegis.ledger.repos import Repos
from aegis.llm.mock import MockLLMClient
from aegis.reflect.embedder import HashEmbedder
from aegis.reflect.retriever import make_reflection_search
from aegis.reflect.writer import ReflectionEngine
from aegis.replay.loop import ReplayConfig, run_replay
from aegis.settings import get_settings

pytestmark = [pytest.mark.db, requires_db]

UNIVERSE = ["AAPL", "MSFT", "NVDA", "GOOGL", "JPM", "XOM"]
SECTORS = {
    "AAPL": "technology",
    "MSFT": "technology",
    "NVDA": "technology",
    "GOOGL": "communication",
    "JPM": "financials",
    "XOM": "energy",
}


def test_hash_embedder_similarity_structure() -> None:
    e = HashEmbedder()
    a = e.embed("high rsi pullback into earnings, elevated news volume")
    b = e.embed("high rsi pullback, news volume elevated")
    c = e.embed("cheap valuation versus peers with margin expansion")

    def cos(x: list[float], y: list[float]) -> float:
        return sum(p * q for p, q in zip(x, y, strict=False))

    assert cos(a, b) > cos(a, c)
    assert len(a) == 1024


async def test_replay_with_reflections(repos: Repos, experiment_id: str, tmp_path: Path) -> None:
    settings = get_settings()
    calendar = TradingCalendar()
    bundle = ProviderBundle(
        prices=SyntheticPriceProvider(calendar),
        news=SyntheticNewsProvider(),
        fundamentals=SyntheticFundamentalsProvider(),
    )
    llm = MockLLMClient()
    embedder = HashEmbedder()
    engine = ReflectionEngine(
        repos=repos,
        llm=llm,
        embedder=embedder,
        reflection_prompt=(REPO_ROOT / "prompts/reflection/v1.md").read_text(),
        scoring_config=settings.scoring_config,
        budget_config=settings.budget_config,
        universe=UNIVERSE,
        reflect_model="mock",
    )

    async def reflection_hook(exp_id: str, day: date, broker) -> None:
        await engine.run_batch(exp_id, day, broker)

    cfg = ReplayConfig(
        experiment_id=experiment_id,
        start=date(2026, 1, 5),
        end=date(2026, 1, 30),
        universe=UNIVERSE,
        sector_map=SECTORS,
        k=2,
        resume=True,  # fixture pre-created the namespace
    )
    report = await run_replay(
        cfg,
        llm=llm,
        repos=repos,
        cache=ParquetCache(tmp_path / "cache"),
        bundle=bundle,
        calendar=calendar,
        prompts=load_all_prompts(REPO_ROOT / "prompts"),
        budget_config=settings.budget_config,
        scoring_config=settings.scoring_config,
        nightly_hooks=[reflection_hook],
        reflection_search_factory=lambda broker: make_reflection_search(
            repos, embedder, experiment_id
        ),
    )
    assert report.resolved > 0

    n_reflections = repos.reflections.count(experiment_id)
    assert n_reflections > 0, "notable resolutions should have produced post-mortems"

    # fingerprints are ticker-free (blind-safe, transferable)
    for row in repos.db.fetch_all(
        "select body from reflections where experiment_id = %s", (experiment_id,)
    ):
        fingerprint = (row["body"] or {}).get("setup_fingerprint", "")
        for ticker in UNIVERSE:
            assert ticker not in fingerprint

    # retrieval works and is agent-scoped
    search = make_reflection_search(repos, embedder, experiment_id)
    agents_with = {
        r["agent_id"]
        for r in repos.db.fetch_all(
            "select distinct agent_id from reflections where experiment_id = %s",
            (experiment_id,),
        )
    }
    assert agents_with
    agent = sorted(agents_with)[0]
    matches = search(agent, "directional setup with elevated volatility")
    assert matches
    assert all("lesson" in m for m in matches)

    # attribution: later predictions cite retrieved reflections (FR-IMPROVE-4)
    cited = repos.db.fetch_one(
        """
        select count(*) as n from predictions
        where experiment_id = %s and cardinality(reflections_used) > 0
        """,
        (experiment_id,),
    )
    assert cited is not None and cited["n"] > 0
