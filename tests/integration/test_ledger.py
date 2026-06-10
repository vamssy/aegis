"""Ledger round-trip + append-only adversarial tests (FR-LEDGER-1, FR-PRED-5)."""

from datetime import date

import psycopg
import pytest

from aegis.core.types import Outcome
from aegis.ledger.models import PredictionRecord, ResolutionRecord
from aegis.ledger.repos import Repos
from tests.conftest import DSN, requires_db

pytestmark = [pytest.mark.db, requires_db]


def _make_prediction(repos: Repos, experiment_id: str) -> tuple:
    session_id = repos.sessions.insert(experiment_id, date(2026, 3, 12), [{"ticker": "AAPL"}])
    debate_id = repos.debates.insert(session_id, "AAPL", {"stage": "test"})
    version = repos.prompt_versions.ensure("technical", "test prompt body")
    record = PredictionRecord(
        debate_id=debate_id,
        session_id=session_id,
        experiment_id=experiment_id,
        agent_id="technical",
        prompt_version=version,
        ticker="AAPL",
        claim_type="CLOSE_VS_REFERENCE",
        direction="above",
        threshold_pct=2.0,
        horizon_days=5,
        probability=0.62,
        reference_close=187.23,
        as_of=date(2026, 3, 12),
        resolve_on=date(2026, 3, 19),
        evidence=[{"kind": "technical", "description": "RSI 71", "source_ref": "rsi_14"}],
        reasoning_summary="test",
        p_initial=0.66,
    )
    prediction_id = repos.predictions.insert(record)
    return session_id, debate_id, prediction_id


def test_prediction_roundtrip(repos: Repos, experiment_id: str) -> None:
    _, _, prediction_id = _make_prediction(repos, experiment_id)
    due = repos.predictions.due_for_resolution(experiment_id, date(2026, 3, 19))
    assert len(due) == 1
    assert due[0]["id"] == prediction_id
    assert float(due[0]["probability"]) == 0.62


def test_resolution_idempotent(repos: Repos, experiment_id: str) -> None:
    _, _, prediction_id = _make_prediction(repos, experiment_id)
    res = ResolutionRecord(
        prediction_id=prediction_id,
        outcome=Outcome.TRUE,
        actual_value=192.10,
        resolution_detail={"reference_close": 187.23},
    )
    assert repos.resolutions.insert(res) is True
    assert repos.resolutions.insert(res) is False  # second insert is a no-op
    pairs = repos.predictions.resolved_pairs(experiment_id)
    assert len(pairs) == 1
    assert pairs[0].o == 1


def test_resolved_pairs_excludes_void(repos: Repos, experiment_id: str) -> None:
    _, _, prediction_id = _make_prediction(repos, experiment_id)
    repos.resolutions.insert(
        ResolutionRecord(
            prediction_id=prediction_id,
            outcome=Outcome.VOID,
            actual_value=None,
            resolution_detail={"reason": "missing price"},
        )
    )
    assert repos.predictions.resolved_pairs(experiment_id) == []
    assert len(repos.predictions.resolved_pairs(experiment_id, include_void=True)) == 1


def test_prompt_version_idempotent(repos: Repos) -> None:
    a = repos.prompt_versions.ensure("technical", "same body")
    b = repos.prompt_versions.ensure("technical", "same body")
    assert a == b
    assert len(a) == 12


def test_predictions_append_only_at_db_level(repos: Repos, experiment_id: str) -> None:
    """Adversarial: the application role must not be able to UPDATE/DELETE the ledger."""
    _, _, prediction_id = _make_prediction(repos, experiment_id)
    app_dsn = DSN.replace("aegis:aegis@", "aegis_app:aegis_app@")
    with psycopg.connect(app_dsn) as conn, conn.cursor() as cur:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            cur.execute(
                "update predictions set probability = 0.95 where id = %s", (prediction_id,)
            )
        conn.rollback()
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            cur.execute("delete from predictions where id = %s", (prediction_id,))
        conn.rollback()
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            cur.execute("update resolutions set outcome = 'TRUE'")
        conn.rollback()


def test_runs_accounting(repos: Repos, experiment_id: str) -> None:
    run_id = repos.runs.start("session", experiment_id)
    repos.runs.finish(run_id, "complete", {"k": 5}, tokens_in=1000, tokens_out=500, cost_usd=0.12)
    assert repos.runs.month_to_date_cost() >= 0.12
