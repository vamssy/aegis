"""DB-row dataclasses mirroring the §11 DDL."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any
from uuid import UUID

from aegis.core.types import Outcome


@dataclass(slots=True)
class PredictionRecord:
    debate_id: UUID
    session_id: UUID
    experiment_id: str
    agent_id: str
    prompt_version: str
    ticker: str
    claim_type: str
    direction: str
    threshold_pct: float
    horizon_days: int
    probability: float
    reference_close: float
    as_of: date
    resolve_on: date
    evidence: list[dict[str, Any]]
    reasoning_summary: str
    p_initial: float | None = None
    reflections_used: list[UUID] = field(default_factory=list)
    weights_snapshot: dict[str, float] | None = None
    fabrication_flag: bool = False
    id: UUID | None = None  # filled on insert


@dataclass(slots=True)
class ResolutionRecord:
    prediction_id: UUID
    outcome: Outcome
    actual_value: float | None
    resolution_detail: dict[str, Any]


@dataclass(slots=True)
class ResolvedPair:
    """A prediction joined with its resolution, in resolution order."""

    prediction_id: UUID
    agent_id: str
    ticker: str
    as_of: date
    probability: float
    outcome: Outcome
    resolved_at: datetime
    claim_type: str
    direction: str
    threshold_pct: float
    horizon_days: int

    @property
    def o(self) -> int:
        return 1 if self.outcome is Outcome.TRUE else 0


@dataclass(slots=True)
class AgentScoreRow:
    experiment_id: str
    agent_id: str
    window_kind: str
    as_of: date
    n: int
    brier: float | None
    log_loss: float | None
    ece: float | None
    bins: list[dict[str, Any]] | None
    vs_baseline_coin: float | None
    vs_baseline_baserate: float | None
    ci_low: float | None
    ci_high: float | None
