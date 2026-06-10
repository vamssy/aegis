"""Deterministic synthesizer (FR-SYNTH-1, ADR-002): the house probability is a
calibration-weighted mean, not an LLM output — determinism, auditability, and
"a weighted mean via an LLM would be sampling noise cosplaying as judgment".
"""

from __future__ import annotations

from collections.abc import Sequence

from aegis.scoring.brier import PO, mean_brier

EPSILON = 0.05
WEIGHT_WINDOW = 60
COLD_START_MIN_N = 20


def rolling_brier(pairs: Sequence[PO], window: int = WEIGHT_WINDOW) -> tuple[float | None, int]:
    """Mean Brier over the trailing `window` resolved predictions. Returns (brier, n)."""
    if not pairs:
        return None, 0
    tail = list(pairs)[-window:]
    return mean_brier(tail), len(tail)


def compute_weights(
    agent_briers: dict[str, tuple[float | None, int]],
    epsilon: float = EPSILON,
    min_n: int = COLD_START_MIN_N,
) -> dict[str, float]:
    """w_i = 1/(rolling_brier_i + ε), normalized. Equal weights until EVERY agent
    has >= min_n resolved predictions (cold start, FR-SYNTH-1)."""
    agents = sorted(agent_briers)
    if not agents:
        return {}
    cold = any(n < min_n or b is None for b, n in agent_briers.values())
    if cold:
        return dict.fromkeys(agents, round(1.0 / len(agents), 6))
    raw = {a: 1.0 / (agent_briers[a][0] + epsilon) for a in agents}  # type: ignore[operator]
    total = sum(raw.values())
    return {a: round(w / total, 6) for a, w in raw.items()}


def house_probability(weights: dict[str, float], probabilities: dict[str, float]) -> float:
    """p_house = Σ(w_i · p_i) / Σ(w_i) over agents present in both maps."""
    agents = [a for a in probabilities if a in weights]
    if not agents:
        raise ValueError("no agent probabilities to synthesize")
    total_w = sum(weights[a] for a in agents)
    if total_w == 0:
        raise ValueError("zero total weight")
    p = sum(weights[a] * probabilities[a] for a in agents) / total_w
    return round(min(0.95, max(0.05, p)), 3)
