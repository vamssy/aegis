"""Pydantic schemas for the debate protocol (FR-PRED-*, FR-DEBATE-*).

`PredictionDraft` is what an agent emits (auto-filled fields absent); the system
promotes it to a full `Prediction` by filling reference_close, agent_id,
prompt_version, session_id and as_of (FR-PRED-1).
"""

from __future__ import annotations

from datetime import date
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from aegis.core.types import (
    AGENT_DISPLAY_NAMES,
    ALLOWED_HORIZONS,
    P_MAX,
    P_MIN,
    ClaimType,
    Direction,
)

_DISPLAY_TO_ID = {v.lower(): k for k, v in AGENT_DISPLAY_NAMES.items()}
_RUBRIC_DIMS = frozenset(
    {
        "evidence_grounding",
        "logical_coherence",
        "rebuttal_quality",
        "intellectual_honesty",
        "calibration_discipline",
    }
)
_AGENT_NAME_KEYS = ("agent_id", "agent", "analyst", "name", "id")


def _word_count(text: str) -> int:
    return len(text.split())


# Tolerant coercion of near-miss enum values from weaker OSS models (e.g. NVIDIA
# free tier). Canonical values are always stored; this only rescues synonyms that
# would otherwise be dropped. Anthropic/mock already emit canonical values, so
# these are no-ops there.
_DIRECTION_ALIASES = {
    "up": "above",
    "long": "above",
    "bullish": "above",
    "higher": "above",
    "rise": "above",
    "gain": "above",
    "over": "above",
    "greater": "above",
    "down": "below",
    "short": "below",
    "bearish": "below",
    "lower": "below",
    "fall": "below",
    "drop": "below",
    "under": "below",
    "less": "below",
}
_CLAIM_TYPE_ALIASES = {
    "price": "CLOSE_VS_REFERENCE",
    "close": "CLOSE_VS_REFERENCE",
    "close_vs_reference": "CLOSE_VS_REFERENCE",
    "level": "CLOSE_VS_REFERENCE",
    "touch": "TOUCH_WITHIN_HORIZON",
    "touch_within_horizon": "TOUCH_WITHIN_HORIZON",
    "intraday": "TOUCH_WITHIN_HORIZON",
    "any_day": "TOUCH_WITHIN_HORIZON",
}
_EVIDENCE_KIND_ALIASES = {
    "fundamentals": "fundamental",
    "financials": "fundamental",
    "earnings": "fundamental",
    "earnings_history": "fundamental",
    "valuation": "fundamental",
    "peer_comparison": "fundamental",
    "price": "technical",
    "indicator": "technical",
    "indicators": "technical",
    "chart": "technical",
    "volume": "technical",
    "momentum": "technical",
    "sentiment": "news",
    "headline": "news",
    "headlines": "news",
    "article": "news",
    "reflection": "memory",
    "lesson": "memory",
    "past": "memory",
}


def _coerce(value: object, aliases: dict[str, str], canonical: set[str]) -> object:
    if isinstance(value, str):
        v = value.strip()
        if v in canonical:
            return v
        low = v.lower()
        if low in aliases:
            return aliases[low]
        # last resort: a partial match ("above +2%" -> "above")
        for key, target in aliases.items():
            if key in low and target not in aliases:  # avoid alias-of-alias loops
                return target
    return value


class EvidenceItem(BaseModel):
    model_config = ConfigDict(frozen=True)

    kind: Literal["technical", "fundamental", "news", "memory"]
    description: str = Field(..., min_length=3)
    source_ref: str = Field(..., min_length=1)

    @field_validator("kind", mode="before")
    @classmethod
    def _normalize_kind(cls, v: object) -> object:
        return _coerce(v, _EVIDENCE_KIND_ALIASES, {"technical", "fundamental", "news", "memory"})

    @field_validator("description")
    @classmethod
    def _max_40_words(cls, v: str) -> str:
        if _word_count(v) > 40:
            raise ValueError("evidence description must be <= 40 words")
        return v


class ClaimSpec(BaseModel):
    """The resolvable core of a prediction; also the synthesizer's alignment unit."""

    model_config = ConfigDict(frozen=True)

    claim_type: ClaimType
    direction: Direction
    threshold_pct: float
    horizon_days: int

    @field_validator("horizon_days")
    @classmethod
    def _allowed_horizon(cls, v: int) -> int:
        if v not in ALLOWED_HORIZONS:
            raise ValueError(f"horizon_days must be one of {ALLOWED_HORIZONS}")
        return v


class PredictionDraft(BaseModel):
    """Agent-emitted prediction, before system auto-fill."""

    ticker: str
    claim_type: ClaimType
    direction: Direction
    threshold_pct: float
    horizon_days: int
    probability: float
    evidence: list[EvidenceItem] = Field(..., min_length=2, max_length=6)
    reasoning_summary: str

    @field_validator("claim_type", mode="before")
    @classmethod
    def _normalize_claim_type(cls, v: object) -> object:
        return _coerce(v, _CLAIM_TYPE_ALIASES, {"CLOSE_VS_REFERENCE", "TOUCH_WITHIN_HORIZON"})

    @field_validator("direction", mode="before")
    @classmethod
    def _normalize_direction(cls, v: object) -> object:
        return _coerce(v, _DIRECTION_ALIASES, {"above", "below"})

    @field_validator("horizon_days")
    @classmethod
    def _allowed_horizon(cls, v: int) -> int:
        if v not in ALLOWED_HORIZONS:
            raise ValueError(f"horizon_days must be one of {ALLOWED_HORIZONS}")
        return v

    @field_validator("probability")
    @classmethod
    def _bounded_probability(cls, v: float) -> float:
        if not (P_MIN <= v <= P_MAX):
            raise ValueError(f"probability must be in [{P_MIN}, {P_MAX}] (FR-PRED-3)")
        return v

    @field_validator("reasoning_summary")
    @classmethod
    def _max_120_words(cls, v: str) -> str:
        if _word_count(v) > 120:
            raise ValueError("reasoning_summary must be <= 120 words")
        return v

    @property
    def claim(self) -> ClaimSpec:
        return ClaimSpec(
            claim_type=self.claim_type,
            direction=self.direction,
            threshold_pct=self.threshold_pct,
            horizon_days=self.horizon_days,
        )


class Prediction(PredictionDraft):
    """Fully-promoted prediction as committed to the ledger (FR-PRED-1)."""

    reference_close: float
    agent_id: str
    prompt_version: str
    session_id: UUID
    as_of: date
    p_initial: float | None = None  # FR-DEBATE-5
    reflections_used: list[UUID] = Field(default_factory=list)
    weights_snapshot: dict[str, float] | None = None  # house only (FR-IMPROVE-4)
    fabrication_flag: bool = False


class Proposal(BaseModel):
    """PROPOSE stage output (FR-DEBATE-2)."""

    draft: PredictionDraft
    thesis: str
    reflection_note: str | None = None  # FR-AGENT-4: did retrieved reflections move the estimate?

    @field_validator("thesis")
    @classmethod
    def _max_200_words(cls, v: str) -> str:
        if _word_count(v) > 200:
            raise ValueError("thesis must be <= 200 words")
        return v


class Rebuttal(BaseModel):
    """REBUT stage output, one per peer (FR-DEBATE-3)."""

    target_agent: str
    target_evidence_ref: str
    attack: str
    severity: int = Field(..., ge=1, le=5)

    @field_validator("attack")
    @classmethod
    def _max_80_words(cls, v: str) -> str:
        if _word_count(v) > 80:
            raise ValueError("attack must be <= 80 words")
        return v


class RebuttalBundle(BaseModel):
    """All rebuttals authored by one agent in one debate."""

    rebuttals: list[Rebuttal] = Field(..., min_length=1, max_length=2)


class RebuttalResponse(BaseModel):
    target_agent: str
    accepted: bool
    justification: str


class Revision(BaseModel):
    """REVISE & COMMIT stage output (FR-DEBATE-4)."""

    final: PredictionDraft
    responses: list[RebuttalResponse]
    revision_note: str


class RubricItem(BaseModel):
    score: int = Field(..., ge=0, le=5)
    justification: str = ""

    @model_validator(mode="before")
    @classmethod
    def _coerce(cls, data: object) -> object:
        # Some models emit a bare number instead of {score, justification}.
        if isinstance(data, (int, float)):
            return {"score": int(round(data)), "justification": ""}
        return data


class AgentRubric(BaseModel):
    """Critic's five-dimension scorecard for one analyst (FR-CRITIC-1)."""

    evidence_grounding: RubricItem
    logical_coherence: RubricItem
    rebuttal_quality: RubricItem
    intellectual_honesty: RubricItem
    calibration_discipline: RubricItem

    def composite(self, weights: dict[str, float] | None = None) -> float:
        dims = {
            "evidence_grounding": self.evidence_grounding.score,
            "logical_coherence": self.logical_coherence.score,
            "rebuttal_quality": self.rebuttal_quality.score,
            "intellectual_honesty": self.intellectual_honesty.score,
            "calibration_discipline": self.calibration_discipline.score,
        }
        w = dict.fromkeys(dims, 1.0) | (weights or {})
        total_w = sum(w[k] for k in dims)
        return sum(dims[k] * w[k] for k in dims) / total_w


class CriticOutput(BaseModel):
    """Critic's full output for one debate: rubric per analyst."""

    scores: dict[str, AgentRubric]

    @model_validator(mode="before")
    @classmethod
    def _normalize(cls, data: object) -> object:
        """Accept both {scores:{id:rubric}} and {critic_scores:[{agent,...dims}]}
        (weaker/other models phrase it either way); key by canonical agent_id."""
        if not isinstance(data, dict):
            return data
        raw = data.get("scores")
        if raw is None:
            raw = data.get("critic_scores") or data.get("agent_scores")
        if raw is None:
            return data
        if isinstance(raw, list):
            out: dict[str, dict] = {}
            for item in raw:
                if not isinstance(item, dict):
                    continue
                name = next((str(item[k]) for k in _AGENT_NAME_KEYS if k in item), None)
                if name is None:
                    continue
                agent_id = _DISPLAY_TO_ID.get(name.lower(), name.lower())
                rubric = item.get("rubric")
                if not isinstance(rubric, dict):
                    rubric = {k: v for k, v in item.items() if k in _RUBRIC_DIMS}
                out[agent_id] = rubric
            raw = out
        elif isinstance(raw, dict):
            raw = {_DISPLAY_TO_ID.get(k.lower(), k): v for k, v in raw.items()}
        return {"scores": raw}


class HouseView(BaseModel):
    """Synthesizer output (FR-SYNTH-1/2)."""

    claim: ClaimSpec
    probability: float
    weights: dict[str, float]
    aligned_probabilities: dict[str, float]
    memo: str | None = None


class AlignmentAnswer(BaseModel):
    """A non-aligned agent's probability for the designated house claim (FR-SYNTH-2)."""

    probability: float = Field(..., ge=P_MIN, le=P_MAX)


class StageError(BaseModel):
    stage: str
    agent_id: str | None = None
    error: str
