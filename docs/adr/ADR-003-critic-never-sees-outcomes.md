# ADR-003: The Critic never sees outcomes

**Status:** accepted

## Context
In noisy domains, outcome signal is slow and luck-dominated: a sloppy argument
can win and a rigorous one can lose. If the Critic knew outcomes, its scores
would collapse into outcome echo and teach nothing about reasoning.

## Decision
The Critic scores each analyst's full debate performance on a fixed five-
dimension rubric **immediately after commits and before any outcome is
knowable**. Its prompt explicitly forbids considering whether a call will prove
correct. Critic scores are stored separately from resolutions; the two streams
meet only in the process–outcome correlation analysis.

## Rationale
This is the process-reward vs outcome-reward separation. Process scores are
available immediately (fast feedback for reflection and prompt evolution), and
measuring their correlation with eventual outcomes is the project's flagship
research artifact rather than a contaminated input.

## Consequences
The Critic can reward eloquent-but-wrong reasoning; the correlation analysis is
designed to expose exactly how often that happens. Critic drift across model or
prompt updates is monitored by re-scoring past debates (FR-CRITIC-5).
