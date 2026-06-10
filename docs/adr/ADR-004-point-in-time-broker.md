# ADR-004: Point-in-time data broker

**Status:** accepted

## Context
Lookahead bias is the classic backtest killer, and in an agentic system any of
a dozen tools could accidentally read tomorrow's price. Discipline by convention
("please filter by date") does not survive refactoring.

## Decision
All market data access flows through a single `DataBroker` constructed with an
`as_of` date:
- every public method hard-filters rows to `date ≤ as_of`, with a second
  assertion on the post-filter frame;
- explicit future requests raise `LookaheadViolationError`;
- indicators are computed **inside** the broker on the already-filtered series
  (the classic leak is computing on the full series and truncating afterwards);
- no agent or tool imports a data library directly — the tool registry only
  receives a broker;
- replay runs the broker in `offline=True` after a one-time prefetch, so a
  replay cannot even reach the network.

An adversarial test suite attempts future access through every public method and
asserts the violation; another asserts indicator equality with and without
future rows present in the cache.

## Consequences
A single chokepoint to audit. Marginal overhead from per-day filtering, which is
irrelevant next to LLM latency.
