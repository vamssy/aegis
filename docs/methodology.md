# Aegis Methodology

This page is written like a model card: what the system measures, how, and where
it can mislead you. It is rendered verbatim on the public dashboard.

## What a prediction is

Every prediction is a schema-validated, falsifiable, time-bound probabilistic
claim committed by one agent in one debate:

- **Claim types (v1, deliberately narrow):**
  - `CLOSE_VS_REFERENCE` — "the close on the Nth trading day after the as-of date
    is above/below `reference_close × (1 + threshold_pct/100)`."
  - `TOUCH_WITHIN_HORIZON` — "the close exceeds that target on *any* trading day
    within the horizon" (resolved on first touch or at expiry).
- **Horizons:** 3, 5, 10, or 21 NYSE trading days (never calendar days; holidays
  are handled by `pandas_market_calendars`).
- **Probability clamps:** every probability lies in [0.05, 0.95]. This prevents
  degenerate 0/1 forecasts that break log loss and teach nothing about calibration.
- **Immutability:** predictions are append-only. The application database role has
  no UPDATE/DELETE grant on the predictions or resolutions tables, and an
  adversarial test asserts this.

## Scoring

For a resolved prediction with forecast probability *p* and outcome *o* ∈ {0, 1}:

- **Brier contribution:** B = (p − o)². Lower is better. An always-0.5 forecaster
  scores 0.25.
- **Log loss:** −[o·ln p + (1−o)·ln(1−p)], finite because of the probability clamps.
- **Calibration / ECE:** probabilities are binned into 9 bins ([0.05–0.15) …
  [0.85–0.95]); ECE = Σ (nᵢ/N)·|mean confidenceᵢ − empirical frequencyᵢ|.
- **Rolling windows are count-based** (trailing 30/60/90 *resolved predictions*),
  not calendar-based, for statistical stability.
- **Skill score:** 1 − B_agent / B_baseline.

VOID resolutions (data problems, see below) are excluded from every metric.

## Baselines (non-negotiable)

Every agent metric is shown against two baselines computed on the **identical
claim set**:

1. **Coin flip** — p = 0.5 for every claim (Brier 0.25 by construction).
2. **Base-rate forecaster** — the historical frequency of each claim
   type/threshold/horizon being true, computed from 5 years of universe price
   history *prior to the evaluation window*. An agent that can't beat the base
   rate is honestly shown not beating it. This also defuses probability-shrinking
   reward hacks: a shrinker converges to zero skill score, not a good one.

## The improvement headline

The headline metric compares the first rolling window of 30 resolved predictions
with the latest one: Δ% = (B_first − B_latest)/B_first, with a 90% bootstrap
confidence interval (1,000 resamples, seeded). **We claim improvement publicly
only when the CI excludes zero.** Anything else is reported as a null result.

## VOID rules

A resolution is VOID — excluded from scoring — when:

- the closing price on the resolution day is missing (delisting, data outage), or
- more than 50% of the horizon's trading days have no price (halts), or
- (dual-source mode) two sources disagree on the close by more than 0.5%.

## Point-in-time discipline (lookahead bias)

All market data flows through a single `DataBroker` constructed with an `as_of`
date. It hard-filters every row to `date ≤ as_of` and raises
`LookaheadViolationError` on any request beyond it. Technical indicators are
computed *inside* the broker on the already-filtered series, so the classic
"compute on the full series, truncate later" leak is structurally impossible.
An adversarial CI suite attempts future-data access through every public method
and asserts the violation fires, and asserts indicator values are identical
whether or not the cache holds data beyond `as_of`.

## Training-data contamination

A language model may "remember" historical outcomes from its training data,
which would inflate replay (backtest) results. Three mitigations, all disclosed:

1. **Recent-window preference** — replay windows are chosen after the model's
   training cutoff where feasible.
2. **Blind mode** — tickers are pseudonymized (e.g. AAPL → EQUITY_07), company
   names and aliases are scrubbed from news text, and absolute dates are replaced
   with relative day offsets. Comparing a blind replay against a named replay on
   the same window *quantifies* the contamination effect rather than hiding it.
3. **The live forward ledger is the real evidence.** Replay is a development
   tool; the live ledger accumulates timestamped predictions in real time and
   cannot be contaminated.

## Process vs outcome

The Critic scores each analyst's *reasoning quality* on a five-dimension rubric
(evidence grounding, logical coherence, rebuttal quality, intellectual honesty,
calibration discipline) **before any outcome is knowable**, and is explicitly
forbidden from considering whether the call will prove correct. The dashboard
reports the Spearman correlation between process scores and Brier contributions
with a bootstrap CI — in noisy domains, whether good reasoning predicts good
outcomes is itself the research question. (Note: *negative* ρ means better
process accompanies better Brier, since lower Brier is better.)

## Independence caveats

Predictions made the same week on correlated tickers are not independent
observations; effective sample sizes are smaller than the displayed n. We
disclose this rather than model it. Bootstrap CIs treat contributions as
exchangeable, which understates uncertainty under cross-sectional correlation.

## Audits

- **Reward hacking:** a split-half audit flags collapsing probability variance
  with flat resolution skill (base-rate farming), using the Murphy decomposition
  (Brier = reliability − resolution + uncertainty).
- **Critic drift:** past debates are periodically re-scored by the current
  Critic; mean absolute composite deltas beyond a threshold raise a review flag.
- **Synthetic mode disclosure:** when run without API keys, Aegis uses clearly
  labeled deterministic synthetic market data and a mock LLM so the entire
  pipeline (including this dashboard) can be demonstrated at $0. Synthetic
  experiments are tagged as such in the experiment selector.

## Disclaimer

> Aegis is an AI-evaluation research project. It does not execute trades, manage
> assets, or provide investment, legal, or tax advice. All predictions are
> experimental outputs of language-model agents, are frequently wrong, and are
> published solely to measure and improve machine reasoning. Do not make
> financial decisions based on anything shown here.
