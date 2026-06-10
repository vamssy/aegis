"""Tool capability separation (FR-AGENT-1), repair-retry (FR-PRED-1), and the
fabrication checker (FR-AGENT-5)."""

from datetime import date

import pytest

from aegis.agents.fabrication import check_fabrication
from aegis.agents.runner import extract_json, run_agent_stage
from aegis.agents.tools import TOOL_ALLOWLIST, ToolContext, ToolRegistry
from aegis.core.calendar import TradingCalendar
from aegis.core.errors import ToolAccessError
from aegis.core.types import Stage
from aegis.data.broker import DataBroker, ProviderBundle
from aegis.data.cache import ParquetCache
from aegis.data.providers.synthetic import (
    SyntheticFundamentalsProvider,
    SyntheticNewsProvider,
    SyntheticPriceProvider,
)
from aegis.debate.schemas import Proposal
from aegis.llm.base import LLMCallMeta
from aegis.llm.mock import FaultPlan, MockLLMClient

AS_OF = date(2026, 3, 12)


@pytest.fixture(scope="module")
def broker(tmp_path_factory: pytest.TempPathFactory) -> DataBroker:
    calendar = TradingCalendar()
    return DataBroker(
        AS_OF,
        ParquetCache(tmp_path_factory.mktemp("cache")),
        ProviderBundle(
            prices=SyntheticPriceProvider(calendar),
            news=SyntheticNewsProvider(),
            fundamentals=SyntheticFundamentalsProvider(),
        ),
        calendar,
        sector_map={"AAPL": "technology", "MSFT": "technology"},
    )


# ---- capability separation ----


def test_technical_cannot_read_news(broker: DataBroker) -> None:
    registry = ToolRegistry(ToolContext(broker=broker, agent_id="technical"))
    with pytest.raises(ToolAccessError):
        registry.execute("get_company_news", {"ticker": "AAPL"})


def test_fundamental_cannot_read_indicators(broker: DataBroker) -> None:
    registry = ToolRegistry(ToolContext(broker=broker, agent_id="fundamental"))
    with pytest.raises(ToolAccessError):
        registry.execute("get_indicators", {"ticker": "AAPL"})


def test_sentiment_cannot_read_fundamentals(broker: DataBroker) -> None:
    registry = ToolRegistry(ToolContext(broker=broker, agent_id="sentiment"))
    with pytest.raises(ToolAccessError):
        registry.execute("get_fundamentals", {"ticker": "AAPL"})


def test_allowlists_are_disjoint_except_reflections() -> None:
    sets = {a: set(t) - {"search_reflections"} for a, t in TOOL_ALLOWLIST.items()}
    assert sets["technical"] & sets["fundamental"] == set()
    assert sets["technical"] & sets["sentiment"] == set()
    assert sets["fundamental"] & sets["sentiment"] == set()
    for tools in TOOL_ALLOWLIST.values():
        assert "search_reflections" in tools  # FR-AGENT-4


def test_allowed_tools_execute(broker: DataBroker) -> None:
    registry = ToolRegistry(ToolContext(broker=broker, agent_id="technical"))
    result = registry.execute("get_indicators", {"ticker": "AAPL"})
    assert result["rsi_14"] > 0
    history = registry.execute("get_price_history", {"ticker": "AAPL"})
    assert len(history) == 30


# ---- extract_json ----


def test_extract_json_variants() -> None:
    assert extract_json('{"a": 1}') == {"a": 1}
    assert extract_json('```json\n{"a": 1}\n```') == {"a": 1}
    assert extract_json('Here you go:\n{"a": {"b": 2}} trailing') == {"a": {"b": 2}}
    import json as _json

    with pytest.raises(_json.JSONDecodeError):
        extract_json("no json here")


# ---- runner with mock: happy path + repair-retry ----


async def test_propose_stage_happy_path(broker: DataBroker) -> None:
    registry = ToolRegistry(ToolContext(broker=broker, agent_id="technical"))
    meta = LLMCallMeta(
        agent_id="technical",
        stage=Stage.PROPOSE,
        ticker="AAPL",
        as_of=AS_OF,
        experiment_id="test",
        debate_key="AAPL",
    )
    result = await run_agent_stage(
        MockLLMClient(),
        meta,
        model="mock",
        system_prompt="system",
        user_payload='{"ticker": "AAPL"}',
        output_model=Proposal,
        registry=registry,
    )
    assert result.error is None
    assert result.output is not None
    draft = result.output.draft
    assert draft.ticker == "AAPL"
    assert 0.05 <= draft.probability <= 0.95
    assert len(draft.evidence) >= 2
    assert "get_indicators" in result.tool_outputs


async def test_repair_retry_on_invalid_json(broker: DataBroker) -> None:
    registry = ToolRegistry(ToolContext(broker=broker, agent_id="technical"))
    meta = LLMCallMeta(
        agent_id="technical",
        stage=Stage.PROPOSE,
        ticker="MSFT",
        as_of=AS_OF,
        experiment_id="test",
        debate_key="MSFT",
    )
    client = MockLLMClient(faults=FaultPlan(invalid_json_first_attempt={("technical", "propose")}))
    result = await run_agent_stage(
        client,
        meta,
        model="mock",
        system_prompt="system",
        user_payload='{"ticker": "MSFT"}',
        output_model=Proposal,
        registry=registry,
    )
    assert result.repairs_used == 1
    assert result.output is not None  # repaired successfully


async def test_repair_exhaustion_drops_output(broker: DataBroker) -> None:
    registry = ToolRegistry(ToolContext(broker=broker, agent_id="technical"))
    meta = LLMCallMeta(
        agent_id="technical",
        stage=Stage.PROPOSE,
        ticker="AAPL",
        as_of=AS_OF,
        experiment_id="test",
        debate_key="AAPL",
    )
    client = MockLLMClient(faults=FaultPlan(invalid_json_first_attempt={("technical", "propose")}))
    result = await run_agent_stage(
        client,
        meta,
        model="mock",
        system_prompt="system",
        user_payload='{"ticker": "AAPL"}',
        output_model=Proposal,
        registry=registry,
        max_repairs=0,
    )
    assert result.output is None
    assert result.error is not None


# ---- determinism ----


async def test_mock_proposals_deterministic(broker: DataBroker) -> None:
    async def run() -> Proposal:
        registry = ToolRegistry(ToolContext(broker=broker, agent_id="technical"))
        meta = LLMCallMeta(
            agent_id="technical",
            stage=Stage.PROPOSE,
            ticker="AAPL",
            as_of=AS_OF,
            experiment_id="test",
            seed=7,
            debate_key="AAPL",
        )
        result = await run_agent_stage(
            MockLLMClient(),
            meta,
            model="mock",
            system_prompt="s",
            user_payload='{"ticker": "AAPL"}',
            output_model=Proposal,
            registry=registry,
        )
        assert result.output is not None
        return result.output

    a, b = await run(), await run()
    assert a.draft.probability == b.draft.probability
    assert a.draft.direction == b.draft.direction


# ---- fabrication checker ----


def test_fabrication_clean_summary() -> None:
    tool_outputs = {"get_indicators": {"rsi_14": 71.2, "sma_20": 187.4}}
    flag, offenders = check_fabrication(
        "RSI-14 at 71.2 with SMA-20 at 187.4 confirms the setup.", tool_outputs
    )
    assert not flag, offenders


def test_fabrication_flags_invented_number() -> None:
    tool_outputs = {"get_indicators": {"rsi_14": 71.2}}
    flag, offenders = check_fabrication(
        "RSI-14 at 71.2 while institutional inflows hit 4.7 billion.", tool_outputs
    )
    assert flag
    assert 4.7 in offenders


def test_fabrication_allows_prediction_numbers() -> None:
    flag, _ = check_fabrication(
        "Probability 0.62 on a 2.0% threshold.", {"t": {}}, allowed_extra=[0.62, 2.0]
    )
    assert not flag


def test_fabrication_tolerates_rounding() -> None:
    tool_outputs = {"x": {"vol": 38.46}}
    flag, _ = check_fabrication("vol regime near 38.5%", tool_outputs)
    assert not flag


def test_fabrication_ignores_small_counts() -> None:
    flag, _ = check_fabrication("3 of 5 signals agree", {"x": {}})
    assert not flag
