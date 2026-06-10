"""Week-2/3 exit criterion: a full mock session produces a complete debate
record in the DB — proposals, rebuttals, revisions, critic scores, house view,
and 4 predictions per debated ticker (3 analysts + house)."""

from datetime import date
from pathlib import Path

import pytest
from tests.conftest import REPO_ROOT, requires_db

from aegis.core.calendar import TradingCalendar
from aegis.data.broker import DataBroker, ProviderBundle
from aegis.data.cache import ParquetCache
from aegis.data.providers.synthetic import (
    SyntheticFundamentalsProvider,
    SyntheticNewsProvider,
    SyntheticPriceProvider,
)
from aegis.debate.session import SessionConfig, load_all_prompts, run_session
from aegis.ledger.repos import Repos
from aegis.llm.mock import MockLLMClient
from aegis.settings import get_settings

pytestmark = [pytest.mark.db, requires_db]

AS_OF = date(2026, 3, 12)
UNIVERSE = ["AAPL", "MSFT", "NVDA", "GOOGL", "AMZN", "META", "JPM", "XOM"]
SECTORS = {
    "AAPL": "technology",
    "MSFT": "technology",
    "NVDA": "technology",
    "GOOGL": "communication",
    "AMZN": "consumer",
    "META": "communication",
    "JPM": "financials",
    "XOM": "energy",
}


@pytest.fixture(scope="module")
def calendar() -> TradingCalendar:
    return TradingCalendar()


async def test_full_session_end_to_end(
    repos: Repos, experiment_id: str, tmp_path: Path, calendar: TradingCalendar
) -> None:
    settings = get_settings()
    broker = DataBroker(
        AS_OF,
        ParquetCache(tmp_path),
        ProviderBundle(
            prices=SyntheticPriceProvider(calendar),
            news=SyntheticNewsProvider(),
            fundamentals=SyntheticFundamentalsProvider(),
        ),
        calendar,
        sector_map=SECTORS,
    )
    cfg = SessionConfig(
        experiment_id=experiment_id,
        universe=UNIVERSE,
        sector_map=SECTORS,
        k=3,
        stream_events=True,
    )
    result = await run_session(
        AS_OF,
        cfg,
        llm=MockLLMClient(),
        broker=broker,
        repos=repos,
        calendar=calendar,
        prompts=load_all_prompts(REPO_ROOT / "prompts"),
        budget_config=settings.budget_config,
        scoring_config=settings.scoring_config,
    )

    assert result.status == "complete", result.errors
    assert result.session_id is not None
    assert len(result.shortlisted) == 3
    assert len(result.debates) == 3

    # Every completed debate carries the full protocol record
    for state in result.debates:
        assert len(state["proposals"]) == 3
        assert len(state["rebuttals"]) == 3
        for rebuttals in state["rebuttals"].values():
            assert len(rebuttals) == 2  # exactly one per peer (FR-DEBATE-3)
        assert len(state["revisions"]) == 3
        assert set(state["critic"].keys()) == set(state["proposals"].keys())
        assert state["house"]["probability"] is not None
        assert "debate_id" in state

    # DB: 4 predictions per debate (3 analysts + house), resolve_on precomputed
    rows = repos.db.fetch_all(
        "select agent_id, count(*) as n from predictions where experiment_id = %s group by agent_id",
        (experiment_id,),
    )
    by_agent = {r["agent_id"]: r["n"] for r in rows}
    assert by_agent == {"technical": 3, "fundamental": 3, "sentiment": 3, "house": 3}

    house_rows = repos.db.fetch_all(
        "select weights_snapshot from predictions where experiment_id = %s and agent_id = 'house'",
        (experiment_id,),
    )
    assert all(r["weights_snapshot"] for r in house_rows)  # FR-IMPROVE-4 attribution

    # debate_events streamed (FR-DASH-4)
    n_events = repos.db.fetch_one(
        """
        select count(*) as n from debate_events e
        join debates d on d.id = e.debate_id
        where d.session_id = %s
        """,
        (result.session_id,),
    )
    assert n_events is not None and n_events["n"] > 10

    # p_initial recorded for persuadability (FR-DEBATE-5)
    p_rows = repos.db.fetch_all(
        "select p_initial, probability from predictions where experiment_id = %s and agent_id != 'house'",
        (experiment_id,),
    )
    assert all(r["p_initial"] is not None for r in p_rows)

    # cost accounting exists and is $0 on mock
    assert result.cost_usd == 0.0
    assert result.tokens_in > 0


async def test_session_idempotent_per_day(
    repos: Repos, experiment_id: str, tmp_path: Path, calendar: TradingCalendar
) -> None:
    settings = get_settings()
    broker = DataBroker(
        AS_OF,
        ParquetCache(tmp_path),
        ProviderBundle(
            prices=SyntheticPriceProvider(calendar),
            news=SyntheticNewsProvider(),
            fundamentals=SyntheticFundamentalsProvider(),
        ),
        calendar,
        sector_map=SECTORS,
    )
    cfg = SessionConfig(experiment_id=experiment_id, universe=UNIVERSE[:4], sector_map=SECTORS, k=2)
    kwargs: dict = dict(
        llm=MockLLMClient(),
        broker=broker,
        repos=repos,
        calendar=calendar,
        prompts=load_all_prompts(REPO_ROOT / "prompts"),
        budget_config=settings.budget_config,
        scoring_config=settings.scoring_config,
    )
    first = await run_session(AS_OF, cfg, **kwargs)
    assert first.status == "complete"
    second = await run_session(AS_OF, cfg, **kwargs)
    assert second.status == "skipped"
