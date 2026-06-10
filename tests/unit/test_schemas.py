"""Validation tests for the prediction schema (FR-PRED-1/2/3)."""

import pytest
from pydantic import ValidationError

from aegis.core.types import ClaimType
from aegis.debate.schemas import (
    AgentRubric,
    EvidenceItem,
    PredictionDraft,
    Proposal,
    Rebuttal,
    RubricItem,
)


def _evidence(n: int = 2) -> list[EvidenceItem]:
    return [
        EvidenceItem(kind="technical", description=f"RSI-14 at {60 + i}", source_ref="rsi_14")
        for i in range(n)
    ]


def _draft(**overrides: object) -> PredictionDraft:
    base: dict = dict(
        ticker="AAPL",
        claim_type=ClaimType.CLOSE_VS_REFERENCE,
        direction="above",
        threshold_pct=2.0,
        horizon_days=5,
        probability=0.62,
        evidence=_evidence(),
        reasoning_summary="RSI elevated with trend confirmation.",
    )
    base.update(overrides)
    return PredictionDraft(**base)


def test_valid_draft() -> None:
    d = _draft()
    assert d.probability == 0.62
    assert d.claim.horizon_days == 5


@pytest.mark.parametrize("p", [0.0, 0.04, 0.96, 1.0])
def test_probability_bounds_rejected(p: float) -> None:
    with pytest.raises(ValidationError):
        _draft(probability=p)


@pytest.mark.parametrize("p", [0.05, 0.5, 0.95])
def test_probability_bounds_accepted(p: float) -> None:
    assert _draft(probability=p).probability == p


@pytest.mark.parametrize("h", [1, 2, 4, 7, 20, 30])
def test_horizon_rejected(h: int) -> None:
    with pytest.raises(ValidationError):
        _draft(horizon_days=h)


@pytest.mark.parametrize("h", [3, 5, 10, 21])
def test_horizon_accepted(h: int) -> None:
    assert _draft(horizon_days=h).horizon_days == h


def test_evidence_min_two() -> None:
    with pytest.raises(ValidationError):
        _draft(evidence=_evidence(1))


def test_evidence_max_six() -> None:
    with pytest.raises(ValidationError):
        _draft(evidence=_evidence(7))
    assert len(_draft(evidence=_evidence(6)).evidence) == 6


def test_reasoning_summary_word_cap() -> None:
    with pytest.raises(ValidationError):
        _draft(reasoning_summary="word " * 121)


def test_evidence_description_word_cap() -> None:
    with pytest.raises(ValidationError):
        EvidenceItem(kind="news", description="w " * 41, source_ref="x")


def test_thesis_word_cap() -> None:
    with pytest.raises(ValidationError):
        Proposal(draft=_draft(), thesis="word " * 201)


def test_rebuttal_constraints() -> None:
    r = Rebuttal(target_agent="sentiment", target_evidence_ref="news_3", attack="ok", severity=4)
    assert r.severity == 4
    with pytest.raises(ValidationError):
        Rebuttal(target_agent="x", target_evidence_ref="y", attack="ok", severity=6)
    with pytest.raises(ValidationError):
        Rebuttal(target_agent="x", target_evidence_ref="y", attack="w " * 81, severity=3)


def test_rubric_composite_equal_weights() -> None:
    item = RubricItem(score=4, justification="solid")
    rubric = AgentRubric(
        evidence_grounding=item,
        logical_coherence=item,
        rebuttal_quality=RubricItem(score=2, justification="generic"),
        intellectual_honesty=item,
        calibration_discipline=item,
    )
    assert rubric.composite() == pytest.approx((4 + 4 + 2 + 4 + 4) / 5)


def test_rubric_composite_weighted() -> None:
    item5 = RubricItem(score=5, justification="a")
    item0 = RubricItem(score=0, justification="b")
    rubric = AgentRubric(
        evidence_grounding=item5,
        logical_coherence=item0,
        rebuttal_quality=item0,
        intellectual_honesty=item0,
        calibration_discipline=item0,
    )
    assert rubric.composite({"evidence_grounding": 4.0}) == pytest.approx(5 * 4 / 8)
