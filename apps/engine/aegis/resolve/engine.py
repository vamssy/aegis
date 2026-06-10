"""Resolution engine: finds expired predictions, fetches closes via the broker
(never directly), writes append-only resolutions. Idempotent (FR-RESOLVE-2)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

import structlog

from aegis.core.calendar import TradingCalendar
from aegis.core.errors import DataUnavailableError
from aegis.core.types import Outcome
from aegis.data.broker import DataBroker
from aegis.ledger.models import ResolutionRecord
from aegis.ledger.repos import Repos
from aegis.resolve.rules import resolve_claim

log = structlog.get_logger()


@dataclass
class ResolutionBatchResult:
    resolved: int = 0
    voided: int = 0
    skipped: int = 0
    outcomes: dict[str, int] = field(default_factory=dict)


def resolve_due(
    broker: DataBroker,
    repos: Repos,
    experiment_id: str,
    as_of: date,
    calendar: TradingCalendar | None = None,
) -> ResolutionBatchResult:
    """Resolve every prediction with resolve_on <= as_of that lacks a resolution.

    The broker's as_of must be >= every resolve_on processed (guaranteed by the
    query bound), so no lookahead is possible.
    """
    calendar = calendar or TradingCalendar()
    result = ResolutionBatchResult()
    due = repos.predictions.due_for_resolution(experiment_id, as_of)
    for row in due:
        ticker: str = row["ticker"]
        pred_as_of: date = row["as_of"]
        horizon: int = row["horizon_days"]
        horizon_days = [
            calendar.add_trading_days(pred_as_of, i) for i in range(1, horizon + 1)
        ]
        closes: dict[date, float] = {}
        try:
            for d in horizon_days:
                close = broker.get_close(ticker, d)
                if close is not None:
                    closes[d] = close
        except DataUnavailableError:
            log.warning("resolution_data_unavailable", ticker=ticker, prediction_id=str(row["id"]))
            result.skipped += 1
            continue
        verdict = resolve_claim(
            claim_type=row["claim_type"],
            direction=row["direction"],
            threshold_pct=float(row["threshold_pct"]),
            reference_close=float(row["reference_close"]),
            horizon_days=horizon_days,
            closes=closes,
        )
        inserted = repos.resolutions.insert(
            ResolutionRecord(
                prediction_id=row["id"],
                outcome=verdict.outcome,
                actual_value=verdict.actual_value,
                resolution_detail=verdict.detail,
            )
        )
        if not inserted:
            result.skipped += 1
            continue
        if verdict.outcome is Outcome.VOID:
            result.voided += 1
        else:
            result.resolved += 1
        result.outcomes[verdict.outcome.value] = result.outcomes.get(verdict.outcome.value, 0) + 1
    return result
