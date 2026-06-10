# ADR-002: The synthesizer is deterministic Python, not an LLM

**Status:** accepted

## Context
The house view aggregates three analyst probabilities into one. An LLM could do
this "judgmentally", but the aggregation is mathematically a weighted mean.

## Decision
`p_house = Σ(wᵢ·pᵢ)/Σ(wᵢ)` with `wᵢ = 1/(rolling_brierᵢ + ε)` computed in pure,
unit-tested Python. Equal weights until every agent has ≥ 20 resolved
predictions. The only LLM involvement is a presentation-only memo that never
feeds back into any scoring path.

## Rationale
Determinism (identical replays), auditability (weights are stored on every house
prediction as `weights_snapshot`), and honesty: using an LLM to compute a
weighted mean would be sampling noise cosplaying as judgment. It would also make
the central self-improvement claim (calibration-weighted ensembling) impossible
to attribute.

## Consequences
The house view's intelligence ceiling is its inputs. That is the point: the
ensemble must earn its existence by beating the best individual agent on the
scoreboard, not by adding opaque machinery.
