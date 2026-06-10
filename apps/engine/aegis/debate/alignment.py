"""Claim alignment (FR-SYNTH-2): designate the modal claim; ties break toward
the canonical 5-day/±2% CLOSE_VS_REFERENCE claim."""

from __future__ import annotations

from collections import Counter

from aegis.core.types import (
    CANONICAL_HORIZON,
    CANONICAL_THRESHOLD_PCT,
    ClaimType,
)
from aegis.debate.schemas import ClaimSpec, PredictionDraft


def _canonical_distance(claim: ClaimSpec) -> tuple[float, float, int]:
    """Sort key: lower = closer to the canonical claim."""
    type_penalty = 0.0 if claim.claim_type is ClaimType.CLOSE_VS_REFERENCE else 1.0
    return (
        type_penalty,
        abs(abs(claim.threshold_pct) - CANONICAL_THRESHOLD_PCT),
        abs(claim.horizon_days - CANONICAL_HORIZON),
    )


def designate_modal_claim(drafts: dict[str, PredictionDraft]) -> ClaimSpec:
    """Most common (type, direction, threshold, horizon) combo; ties toward canonical."""
    if not drafts:
        raise ValueError("no drafts to align")
    counts = Counter(d.claim for d in drafts.values())
    best_count = max(counts.values())
    candidates = [c for c, n in counts.items() if n == best_count]
    candidates.sort(key=_canonical_distance)
    return candidates[0]


def agents_needing_alignment(
    drafts: dict[str, PredictionDraft], claim: ClaimSpec
) -> list[str]:
    return sorted(a for a, d in drafts.items() if d.claim != claim)
