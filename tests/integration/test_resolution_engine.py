"""Week-1 exit criterion (PRD §14): a hand-built prediction gets resolved
end-to-end by the resolution engine against broker prices."""

from datetime import date
from pathlib import Path

import pytest

from aegis.core.calendar import TradingCalendar
from aegis.core.types import Outcome
from aegis.data.broker import DataBroker, ProviderBundle
from aegis.data.cache import ParquetCache
from aegis.data.providers.synthetic import (
    SyntheticFundamentalsProvider,
    SyntheticNewsProvider,
    SyntheticPriceProvider,
)
from aegis.ledger.models import PredictionRecord
from aegis.ledger.repos import Repos
from aegis.resolve.engine import resolve_due
from tests.conftest import requires_db

pytestmark = [pytest.mark.db, requires_db]

AS_OF = date(2026, 3, 12)


def test_hand_built_prediction_resolves(
    repos: Repos, experiment_id: str, tmp_path: Path
) -> None:
    calendar = TradingCalendar()
    bundle = ProviderBundle(
        prices=SyntheticPriceProvider(calendar),
        news=SyntheticNewsProvider(),
        fundamentals=SyntheticFundamentalsProvider(),
    )
    broker_commit = DataBroker(AS_OF, ParquetCache(tmp_path), bundle, calendar)
    reference_close = broker_commit.reference_close("AAPL")
    resolve_on = calendar.add_trading_days(AS_OF, 5)

    session_id = repos.sessions.insert(experiment_id, AS_OF, [{"ticker": "AAPL"}])
    debate_id = repos.debates.insert(session_id, "AAPL", {"hand_built": True})
    version = repos.prompt_versions.ensure("technical", "hand-built test")
    repos.predictions.insert(
        PredictionRecord(
            debate_id=debate_id,
            session_id=session_id,
            experiment_id=experiment_id,
            agent_id="technical",
            prompt_version=version,
            ticker="AAPL",
            claim_type="CLOSE_VS_REFERENCE",
            direction="above",
            threshold_pct=0.0,
            horizon_days=5,
            probability=0.55,
            reference_close=reference_close,
            as_of=AS_OF,
            resolve_on=resolve_on,
            evidence=[{"kind": "technical", "description": "test", "source_ref": "x"}],
            reasoning_summary="hand-built",
        )
    )

    # Not yet due the day before expiry
    early_broker = DataBroker(
        calendar.prev_trading_day(resolve_on), ParquetCache(tmp_path), bundle, calendar
    )
    early = resolve_due(early_broker, repos, experiment_id, calendar.prev_trading_day(resolve_on))
    assert early.resolved + early.voided == 0

    # Due at expiry
    broker_resolve = DataBroker(resolve_on, ParquetCache(tmp_path), bundle, calendar)
    result = resolve_due(broker_resolve, repos, experiment_id, resolve_on)
    assert result.resolved == 1

    pairs = repos.predictions.resolved_pairs(experiment_id)
    assert len(pairs) == 1
    expected_close = broker_resolve.get_close("AAPL", resolve_on)
    assert expected_close is not None
    expected = Outcome.TRUE if expected_close > reference_close else Outcome.FALSE
    assert pairs[0].outcome is expected

    # Idempotent: re-running resolves nothing new
    again = resolve_due(broker_resolve, repos, experiment_id, resolve_on)
    assert again.resolved == 0 and again.skipped == 0
