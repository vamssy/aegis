"""Deterministic synthesizer math (FR-SYNTH-1/2)."""

import pytest

from aegis.core.types import ClaimType
from aegis.debate.alignment import agents_needing_alignment, designate_modal_claim
from aegis.debate.schemas import EvidenceItem, PredictionDraft
from aegis.debate.synthesizer import compute_weights, house_probability, rolling_brier
from aegis.scoring.brier import PO


def _draft(
    direction: str = "above",
    threshold: float = 2.0,
    horizon: int = 5,
    claim_type: ClaimType = ClaimType.CLOSE_VS_REFERENCE,
    p: float = 0.6,
) -> PredictionDraft:
    return PredictionDraft(
        ticker="AAPL",
        claim_type=claim_type,
        direction=direction,  # type: ignore[arg-type]
        threshold_pct=threshold,
        horizon_days=horizon,
        probability=p,
        evidence=[
            EvidenceItem(kind="technical", description="evidence one", source_ref="x"),
            EvidenceItem(kind="technical", description="evidence two", source_ref="y"),
        ],
        reasoning_summary="s",
    )


# ---- weights ----


def test_cold_start_equal_weights() -> None:
    briers = {"technical": (0.20, 10), "fundamental": (0.25, 30), "sentiment": (0.30, 30)}
    w = compute_weights(briers, min_n=20)
    assert w == {
        "technical": pytest.approx(1 / 3),
        "fundamental": pytest.approx(1 / 3),
        "sentiment": pytest.approx(1 / 3),
    }


def test_converged_weights_favor_lower_brier() -> None:
    briers = {"technical": (0.15, 60), "fundamental": (0.25, 60), "sentiment": (0.35, 60)}
    w = compute_weights(briers, epsilon=0.05, min_n=20)
    assert w["technical"] > w["fundamental"] > w["sentiment"]
    assert sum(w.values()) == pytest.approx(1.0, abs=1e-4)
    # hand-check: raw = 1/0.20, 1/0.30, 1/0.40 = 5, 3.333, 2.5
    assert w["technical"] == pytest.approx(5 / (5 + 10 / 3 + 2.5), abs=1e-4)


def test_house_probability_weighted_mean() -> None:
    w = {"a": 0.5, "b": 0.3, "c": 0.2}
    p = {"a": 0.6, "b": 0.4, "c": 0.5}
    assert house_probability(w, p) == pytest.approx(0.5 * 0.6 + 0.3 * 0.4 + 0.2 * 0.5, abs=1e-3)


def test_house_probability_subset_of_agents() -> None:
    # an agent missing a commit is simply excluded, weights renormalize
    w = {"a": 0.5, "b": 0.5}
    p = {"a": 0.8}
    assert house_probability(w, p) == pytest.approx(0.8)


def test_rolling_brier_window() -> None:
    pairs = [PO(0.9, 0)] * 10 + [PO(0.6, 1)] * 60
    b, n = rolling_brier(pairs, window=60)
    assert n == 60
    assert b == pytest.approx(0.16)  # the bad early pairs fell out of the window


# ---- alignment ----


def test_modal_claim_majority() -> None:
    drafts = {
        "technical": _draft(threshold=2.0, horizon=5),
        "fundamental": _draft(threshold=2.0, horizon=5),
        "sentiment": _draft(threshold=1.0, horizon=3),
    }
    claim = designate_modal_claim(drafts)
    assert claim.threshold_pct == 2.0 and claim.horizon_days == 5
    assert agents_needing_alignment(drafts, claim) == ["sentiment"]


def test_modal_claim_tie_breaks_toward_canonical() -> None:
    drafts = {
        "technical": _draft(threshold=1.0, horizon=3),
        "fundamental": _draft(threshold=2.0, horizon=5),
        "sentiment": _draft(threshold=-1.5, horizon=10, direction="below"),
    }
    claim = designate_modal_claim(drafts)
    # three-way tie -> canonical 5d/2% wins
    assert claim.threshold_pct == 2.0
    assert claim.horizon_days == 5


def test_modal_claim_prefers_close_vs_reference_on_tie() -> None:
    drafts = {
        "technical": _draft(claim_type=ClaimType.TOUCH_WITHIN_HORIZON),
        "fundamental": _draft(claim_type=ClaimType.CLOSE_VS_REFERENCE),
    }
    claim = designate_modal_claim(drafts)
    assert claim.claim_type is ClaimType.CLOSE_VS_REFERENCE
