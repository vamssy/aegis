"""Replay harness integration: a short mock replay must produce an interleaved
prediction/resolution stream, daily score snapshots, and experiment isolation
(FR-REPLAY-1/2/3)."""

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


async def _run(repos: Repos, experiment_id: str, tmp_path: Path, resume: bool = False):
    settings = get_settings()
    calendar = TradingCalendar()
    bundle = ProviderBundle(
        prices=SyntheticPriceProvider(calendar),
        news=SyntheticNewsProvider(),
        fundamentals=SyntheticFundamentalsProvider(),
    )
    cfg = ReplayConfig(
        experiment_id=experiment_id,
        start=date(2026, 1, 5),
        end=date(2026, 1, 23),  # 14 trading days (MLK day on Jan 19)
        universe=UNIVERSE,
        sector_map=SECTORS,
        k=2,
        resume=resume,
    )
    return await run_replay(
        cfg,
        llm=MockLLMClient(),
        repos=repos,
        cache=ParquetCache(tmp_path / "cache"),
        bundle=bundle,
        calendar=calendar,
        prompts=load_all_prompts(REPO_ROOT / "prompts"),
        budget_config=settings.budget_config,
        scoring_config=settings.scoring_config,
    )


async def test_replay_interleaves_and_scores(
    repos: Repos, experiment_id: str, tmp_path: Path
) -> None:
    # experiment fixture pre-creates the namespace; replay resumes into it
    report = await _run(repos, experiment_id, tmp_path, resume=True)

    assert report.days_run == 14
    # 2 debates/day × 4 predictions (3 analysts + house)
    assert report.predictions == 14 * 2 * 4
    # 3-day horizons committed early in the window must already be resolved
    assert report.resolved > 0

    # daily snapshots exist for the improvement series
    snapshots = repos.db.fetch_all(
        "select distinct as_of from agent_scores where experiment_id = %s order by as_of",
        (experiment_id,),
    )
    assert len(snapshots) >= 3

    # resolutions never exceed their day (point-in-time: resolve_on <= max day)
    bad = repos.db.fetch_one(
        """
        select count(*) as n from predictions p
        join resolutions r on r.prediction_id = p.id
        where p.experiment_id = %s and p.resolve_on > %s
        """,
        (experiment_id, date(2026, 1, 23)),
    )
    assert bad is not None and bad["n"] == 0

    # rerun with resume: nothing new happens (determinism + idempotence)
    second = await _run(repos, experiment_id, tmp_path, resume=True)
    assert second.days_run == 0
    assert second.days_skipped == 14


async def test_replay_requires_new_or_resume(
    repos: Repos, experiment_id: str, tmp_path: Path
) -> None:
    with pytest.raises(ValueError, match="exists"):
        await _run(repos, experiment_id, tmp_path, resume=False)


async def test_blind_replay_scrubs_agent_facing_text(
    repos: Repos, experiment_id: str, tmp_path: Path
) -> None:
    """FR-CONTAM-2: blind mode pseudonymizes everything agents see; the ledger
    still stores real tickers."""
    settings = get_settings()
    calendar = TradingCalendar()
    bundle = ProviderBundle(
        prices=SyntheticPriceProvider(calendar),
        news=SyntheticNewsProvider(),
        fundamentals=SyntheticFundamentalsProvider(),
    )
    cfg = ReplayConfig(
        experiment_id=experiment_id,
        start=date(2026, 2, 2),
        end=date(2026, 2, 6),
        universe=UNIVERSE,
        sector_map=SECTORS,
        k=2,
        blind=True,
        aliases={"AAPL": ["Apple"], "MSFT": ["Microsoft"], "NVDA": ["Nvidia"]},
        resume=True,
    )
    await run_replay(
        cfg,
        llm=MockLLMClient(),
        repos=repos,
        cache=ParquetCache(tmp_path / "cache"),
        bundle=bundle,
        calendar=calendar,
        prompts=load_all_prompts(REPO_ROOT / "prompts"),
        budget_config=settings.budget_config,
        scoring_config=settings.scoring_config,
    )
    # ledger keeps real tickers
    tickers = {
        r["ticker"]
        for r in repos.db.fetch_all(
            "select distinct ticker from predictions where experiment_id = %s",
            (experiment_id,),
        )
    }
    assert tickers <= set(UNIVERSE) and tickers

    # agent-facing news text inside transcripts is pseudonymized
    import json as _json

    rows = repos.db.fetch_all(
        """
        select d.state from debates d join sessions s on s.id = d.session_id
        where s.experiment_id = %s
        """,
        (experiment_id,),
    )
    assert rows
    for row in rows:
        proposals = row["state"].get("proposals", {})
        sentiment = proposals.get("sentiment")
        if not sentiment:
            continue
        news_out = sentiment.get("tool_outputs", {}).get("get_company_news", [])
        blob = _json.dumps(news_out)
        for ticker in UNIVERSE:
            assert ticker not in blob, f"raw ticker {ticker} leaked into blind tool output"
