# ADR-005: Contamination strategy

**Status:** accepted

## Context
An LLM may have memorized historical market outcomes from its training data, so
even a lookahead-proof replay can be contaminated: the model can "predict" what
it remembers. Pretending otherwise would invalidate the headline chart.

## Decision
Three mitigations, all disclosed on the methodology page rather than buried:
1. **Recent-window preference** — default replay windows start after the model's
   training cutoff where feasible.
2. **Blind mode** — pseudonymized tickers (AAPL → EQUITY_07), alias-scrubbed news
   text, relative dates only. The blind-vs-named delta on the same window is
   *measured and published* as a contamination estimate.
3. **Live forward ledger as ground truth** — daily runs accumulate timestamped
   predictions in real time; replay is positioned as a development tool, the
   live ledger as the proof.

The ledger always stores real tickers; scrubbing happens only at the
agent-facing boundary (tool results and stage payloads), so blind experiments
resolve and score identically to named ones.

## Consequences
Blind mode costs alias-list maintenance and slightly stilted agent text. The
honest framing ("here is the contamination effect we measured") is itself a
differentiator.
