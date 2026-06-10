# AEGIS — Product Requirements Document
### A Self-Improving Multi-Agent Trading Research Platform

| Field | Value |
|---|---|
| **Document version** | 1.0 |
| **Status** | Draft for build |
| **Author** | Vamshi (Product Owner & Engineer) |
| **Last updated** | June 10, 2026 |
| **Target ship date (MVP)** | T + 3 weeks from kickoff |
| **Target ship date (v1.0)** | T + 7 weeks from kickoff |
| **Classification** | Portfolio project — public repo, public demo |

---

## 1. Executive Summary

Aegis is a multi-agent equity research platform in which three specialized analyst agents — Technical, Fundamental, and Sentiment — independently form theses about a fixed universe of stocks, then debate one another through a structured four-stage protocol (Propose → Rebut → Revise → Commit). Every agent is forced to commit **falsifiable, time-bound, probabilistic predictions** to an append-only **Outcome Ledger**. A fourth agent, the **Critic**, scores the *quality of reasoning* in each debate independently of whether the prediction later turns out correct. A **Resolution Engine** automatically verifies every prediction against real market data when its horizon expires, and a **Scoring Engine** computes per-agent Brier scores, calibration curves, and log loss over time.

The system closes the loop with three self-improvement mechanisms: (1) **calibration-weighted ensembling**, where the synthesized "house view" weights each agent by its rolling empirical accuracy; (2) **reflection memory**, where critic-authored post-mortems on resolved predictions are retrieved by agents facing similar setups; and (3) **prompt evolution**, where accumulated post-mortems are periodically distilled into versioned agent instruction updates whose effect is measured with before/after Brier comparison.

A **Replay Mode** runs the entire system over historical data with strict point-in-time discipline, compressing months of simulated operation into hours — enabling the headline demo: a chart of aggregate Brier score **demonstrably declining over simulated time**.

Aegis is explicitly a **research and evaluation platform, not a trading system**. It executes no trades, manages no money, and gives no financial advice. Its sales pitch is calibration improvement, not profit.

**The one-sentence pitch:** *Aegis is a multi-agent system that keeps score on itself — and gets measurably better because of it.*

---

## 2. Problem Statement & Opportunity

### 2.1 The problem with existing "AI trading agent" projects

The portfolio-project landscape is saturated with LLM trading demos that share three fatal flaws:

1. **Unfalsifiable output.** Agents produce vibe-level conclusions ("NVDA looks bullish") that can never be verified, so there is no ground truth and no learning signal.
2. **No memory of being wrong.** Each run is stateless. The system on day 200 is exactly as naive as on day 1.
3. **Multi-agent theater.** Multiple agents exist for show; their disagreements are never adjudicated, weighted, or learned from. The architecture adds cost without adding information.

### 2.2 The opportunity

Markets are the **ideal testbed for agent evaluation research** because predictions about them are (a) falsifiable, (b) precisely time-stamped, (c) free to verify with public data, and (d) endlessly generated. A system that treats market prediction as an *evaluation problem* rather than a *trading problem* can demonstrate genuinely hard, genuinely current AI engineering: structured output enforcement, process-vs-outcome reward separation, probabilistic calibration measurement, episodic memory with retrieval, ensemble weighting, point-in-time data discipline, and contamination-aware backtesting.

### 2.3 Why this matters for the target audience

The primary audience is **AI engineering hiring managers and interviewers** (secondary: the open-source community). They are numb to LangChain demos but respond strongly to: evaluation rigor, awareness of failure modes (lookahead bias, training-data contamination, reward hacking), production observability, and honest scoping. Aegis is designed so that every architectural decision doubles as an interview talking point.

---

## 3. Product Vision & Positioning

### 3.1 Vision statement

> A research platform where AI agents argue like a real investment committee, put their reputations on a public scoreboard, and improve because the scoreboard exists.

### 3.2 Positioning

| Aegis IS | Aegis IS NOT |
|---|---|
| An agent evaluation & self-improvement platform | A trading bot or signal service |
| A calibration measurement system | A returns/alpha generator |
| A research tool with falsifiable outputs | Financial advice in any form |
| A demonstration of process-reward vs outcome-reward design | A production brokerage integration |
| An honest system that publishes its failures | A cherry-picked highlight reel |

### 3.3 Naming & identity

**Aegis** (the shield of Zeus and Athena) — the protection here is *epistemic*: the system shields its conclusions from overconfidence by relentlessly auditing itself. Tagline: **"Agents that keep score."**

---

## 4. Goals, Success Metrics & Non-Goals

### 4.1 Goals

| # | Goal | Metric | Target |
|---|---|---|---|
| G1 | Demonstrable self-improvement | 30-day rolling aggregate Brier score, replay mode | ≥ 15% relative improvement from window 1 to window 4 over 120 simulated trading days |
| G2 | Meaningful agent specialization | Inter-agent prediction correlation | Pairwise correlation of probability estimates < 0.7 (agents must genuinely disagree) |
| G3 | Calibration measurability | Expected Calibration Error (ECE) per agent | ECE computed and plotted for every agent with ≥ 50 resolved predictions |
| G4 | Process/outcome separation | Critic score ↔ outcome correlation analysis | Statistically reportable correlation coefficient with confidence interval |
| G5 | Live forward-test credibility | Live ledger uptime | ≥ 95% of scheduled daily runs complete successfully over 60 days |
| G6 | Demo quality | Time-to-wow in live demo | < 90 seconds from dashboard load to the improvement chart |
| G7 | Code quality signal | Repo hygiene | CI passing, ≥ 70% test coverage on scoring engine, typed Python, README with architecture diagram |

### 4.2 Anti-goals / explicit non-goals

1. **No trade execution.** No brokerage APIs, no paper-trading accounts, no order management. Ever, in any phase.
2. **No returns claims.** The dashboard never displays simulated P&L as a headline metric. (A small "if-you-had-followed" curve may exist in an appendix view, clearly labeled as illustrative.)
3. **No financial advice.** Persistent disclaimer on every surface.
4. **No paid data dependencies** in MVP. Free tiers only.
5. **No user accounts / multi-tenancy** in v1. Single-operator system with a public read-only dashboard.
6. **No options, crypto, or forex** in v1. US large-cap equities only (cleanest free data, highest liquidity, fewest data-quality landmines).
7. **No intraday predictions** in v1. Daily-close granularity only.

---

## 5. Personas & Use Cases

### 5.1 Personas

**P1 — The Interviewer (primary).** Senior/staff AI engineer screening candidates. Has 10 minutes. Wants to know: can this person build agent systems that are *evaluated*, not just *demoed*? Will probe for lookahead bias, contamination, prompt design, and "how do you know it works?"

**P2 — The Operator (Vamshi).** Runs the system daily, monitors failures, reviews debates, tunes prompts via the evolution pipeline, writes the blog post.

**P3 — The Curious Engineer (open source).** Finds the repo, wants to run it locally with their own API key in under 15 minutes.

### 5.2 Core use cases

| ID | Use case | Persona | Flow |
|---|---|---|---|
| UC1 | Watch a live debate | P1, P3 | Open dashboard → pick today's session → watch streamed agent turns with evidence citations |
| UC2 | Audit an agent's track record | P1 | Agent profile page → calibration curve, Brier trend, best/worst calls with full debate transcripts |
| UC3 | Verify self-improvement | P1 | Improvement chart → drill into per-window Brier deltas → inspect what changed (weights, memories, prompt versions) |
| UC4 | Run a replay experiment | P2, P3 | CLI: `aegis replay --start 2026-01-02 --end 2026-05-29 --universe sp20` → results land in a tagged experiment namespace |
| UC5 | Resolve & score predictions | System | Nightly cron resolves expired predictions, updates scores, triggers reflection writing |
| UC6 | Evolve a prompt | P2 | CLI: `aegis evolve --agent technical` → distillation run → new prompt version → A/B replay comparison report |
| UC7 | Local bootstrap | P3 | `git clone` → `cp .env.example .env` → add keys → `docker compose up` → seeded demo data visible |

---

## 6. System Overview & Architecture

### 6.1 High-level architecture

```
                          ┌──────────────────────────────────────────────┐
                          │                 SCHEDULER                    │
                          │   (cron / GitHub Actions / Supabase cron)    │
                          └───────┬──────────────────────────┬───────────┘
                                  │ daily 21:30 UTC          │ nightly 02:00 UTC
                                  ▼                          ▼
┌─────────────────────────────────────────────┐   ┌─────────────────────────┐
│            DEBATE ENGINE (LangGraph)        │   │   RESOLUTION ENGINE     │
│                                             │   │  - fetch closing prices │
│  ┌───────────┐ ┌────────────┐ ┌──────────┐  │   │  - resolve expired      │
│  │ Technical │ │Fundamental │ │Sentiment │  │   │    predictions          │
│  │  Analyst  │ │  Analyst   │ │ Analyst  │  │   │  - write outcomes       │
│  └─────┬─────┘ └─────┬──────┘ └────┬─────┘  │   └────────────┬────────────┘
│        │   PROPOSE   │             │        │                │
│        └──────┬──────┴──────┬──────┘        │                ▼
│               ▼             │               │   ┌─────────────────────────┐
│           REBUT (cross-exam)│               │   │     SCORING ENGINE      │
│               ▼             │               │   │  - Brier / log loss     │
│        REVISE & COMMIT      │               │   │  - calibration / ECE    │
│               ▼             │               │   │  - rolling windows      │
│         ┌──────────┐        │               │   │  - agent weights        │
│         │  CRITIC  │ (process scores)       │   └────────────┬────────────┘
│         └────┬─────┘        │               │                │
│              ▼              ▼               │                ▼
│        ┌──────────────────────────┐         │   ┌─────────────────────────┐
│        │ SYNTHESIZER (house view, │         │   │  REFLECTION ENGINE      │
│        │ calibration-weighted)    │         │   │  - critic post-mortems  │
│        └────────────┬─────────────┘         │   │  - embed & store        │
└─────────────────────┼───────────────────────┘   └────────────┬────────────┘
                      │                                        │
        ┌─────────────▼────────────────────────────────────────▼───────────┐
        │                    SUPABASE / POSTGRES (+ pgvector)               │
        │  sessions · debates · predictions · resolutions · scores ·       │
        │  reflections · agent_prompt_versions · experiments · runs        │
        └─────────────┬─────────────────────────────────────────────────────┘
                      │ (read-only anon role, RLS)
        ┌─────────────▼─────────────┐          ┌──────────────────────────┐
        │   NEXT.JS DASHBOARD       │          │  DATA LAYER (Python)     │
        │  - live debate viewer     │          │  - yfinance (prices)     │
        │  - leaderboard            │          │  - Finnhub (news, fund.) │
        │  - calibration plots      │          │  - FMP (fundamentals)    │
        │  - improvement chart      │          │  - point-in-time cache   │
        └───────────────────────────┘          └──────────────────────────┘
```

### 6.2 Component inventory

| Component | Responsibility | Tech |
|---|---|---|
| Debate Engine | Orchestrates the 4-stage protocol as a typed state machine | Python, LangGraph |
| Analyst Agents ×3 | Generate evidence-grounded predictions using tool calls | Claude API (tool use) |
| Critic Agent | Rubric-scores reasoning quality per agent per debate | Claude API |
| Synthesizer | Produces calibration-weighted house view | Python (deterministic) + LLM for narrative |
| Data Layer | Fetches & caches market data with point-in-time discipline | yfinance, Finnhub, FMP; Parquet cache |
| Outcome Ledger | Append-only store of predictions & resolutions | Postgres (Supabase) |
| Resolution Engine | Verifies expired predictions against actual prices | Python cron job |
| Scoring Engine | Brier, log loss, ECE, rolling windows, agent weights | Python (pure functions, heavily tested) |
| Reflection Engine | Writes/retrieves post-mortems | Claude API + pgvector |
| Prompt Evolution | Distills reflections into versioned prompt updates | Claude API + experiment harness |
| Replay Harness | Day-by-day historical simulation | Python CLI |
| Dashboard | Public read-only visualization | Next.js 14+, Recharts, Supabase JS |
| Observability | Traces, token costs, latency, failure alerts | Langfuse (self-host or free tier) + structured logs |

---

## 7. Core Concepts & Glossary

| Term | Definition |
|---|---|
| **Session** | One complete daily run of the debate engine over the universe: ingestion → debates → commits → critique → synthesis. |
| **Debate** | The 4-stage protocol for one ticker within a session. A session contains N debates (one per shortlisted ticker). |
| **Prediction** | A falsifiable, schema-validated probabilistic claim with a resolution rule and horizon, committed by one agent in one debate. |
| **Resolution** | The ground-truth verdict (TRUE/FALSE/VOID) computed when a prediction's horizon expires. |
| **Brier score** | Mean squared error between forecast probability and binary outcome. Lower is better. Range [0,1]. |
| **Calibration / ECE** | Agreement between stated confidence and empirical frequency. ECE = expected calibration error across probability bins. |
| **Process score** | Critic's rubric score of reasoning quality, assigned *before* the outcome is known. |
| **Outcome score** | Brier/log-loss contribution, assigned *after* resolution. |
| **Reflection** | A critic-authored post-mortem on a resolved prediction, embedded and stored for retrieval. |
| **House view** | The synthesizer's ensemble probability, computed by calibration-weighted aggregation of agent probabilities. |
| **Replay mode** | Historical simulation with point-in-time data discipline and contamination controls. |
| **Live mode** | Forward-running daily operation on real current data. |
| **Experiment** | A tagged namespace isolating one replay configuration's ledger from others, enabling A/B comparison. |
| **Prompt version** | An immutable, hash-identified snapshot of an agent's system prompt; every prediction records which version produced it. |
| **VOID** | Resolution status for predictions invalidated by data issues (halts, delistings, splits without adjusted data, missing prices). Excluded from scoring. |

---
## 8. Functional Requirements

Requirements are numbered `FR-<area>-<n>`. Priority: **P0** = MVP-blocking, **P1** = v1.0, **P2** = stretch.

### 8.1 Universe & Data Ingestion

**FR-DATA-1 (P0).** The system SHALL operate on a fixed, configurable universe defined in `config/universe.yaml`. Default: 20 US large-caps spanning sectors — AAPL, MSFT, NVDA, GOOGL, AMZN, META, TSLA, JPM, V, UNH, JNJ, XOM, CVX, PG, KO, HD, CAT, BA, DIS, NFLX. Rationale: liquid, well-covered by free news APIs, minimal data-quality issues.

**FR-DATA-2 (P0).** Price data SHALL come from yfinance (adjusted OHLCV, daily bars). Every fetch SHALL be cached to local Parquet keyed by `(ticker, as_of_date)` so replay runs are deterministic and rate-limit-safe.

**FR-DATA-3 (P0 — point-in-time discipline).** Every data access SHALL go through a single `DataBroker` class constructed with an `as_of` date. The broker SHALL hard-filter all returned rows to `date <= as_of` and SHALL raise `LookaheadViolationError` if any downstream code requests data beyond `as_of`. **No agent or tool may import data libraries directly** — all access flows through the broker. This is the single most important architectural rule in the codebase.

**FR-DATA-4 (P0).** Technical indicators (SMA 20/50/200, EMA 12/26, RSI-14, MACD, Bollinger Bands, ATR-14, OBV, 20-day realized volatility, 52-week high/low distance, volume z-score) SHALL be computed deterministically in Python (pandas/ta-lib-style functions), never by the LLM. The LLM receives computed values, not raw series to "eyeball."

**FR-DATA-5 (P1).** Fundamental data (P/E, forward P/E, EPS history & surprises, revenue growth, margins, debt/equity, FCF yield, next earnings date) SHALL come from Financial Modeling Prep free tier, with Finnhub as fallback. Cached with `as_of` snapshots. *Known limitation to document honestly: free fundamental APIs are not truly point-in-time (they may restate); the README SHALL disclose this and the replay contamination section (§8.10) addresses it.*

**FR-DATA-6 (P1).** News/sentiment data SHALL come from Finnhub company-news endpoint (free tier: 60 calls/min) filtered to `published_at <= as_of`, supplemented by RSS (Yahoo Finance per-ticker feeds) in live mode. Each headline stored with timestamp, source, URL.

**FR-DATA-7 (P1 — ticker shortlisting).** To control LLM cost, each session SHALL debate only a shortlist of K tickers (default K=5) selected by a deterministic "interestingness" screen: top-K by composite z-score of |1-day return|, volume z-score, news volume, and proximity to 52-week extremes. The screen is code, not LLM, and is logged for reproducibility.

**FR-DATA-8 (P0).** Market calendar awareness: the system SHALL use `pandas_market_calendars` (NYSE) to define trading days; horizons are expressed in **trading days**, and sessions are skipped on holidays.

### 8.2 The Prediction Schema (the atomic unit of the entire system)

**FR-PRED-1 (P0).** Every prediction SHALL validate against this Pydantic model before being accepted; non-conforming agent output triggers up to 2 automatic repair retries (re-prompt with validation errors), after which the prediction is dropped and the failure logged.

```python
class Prediction(BaseModel):
    ticker: str                          # must be in universe
    claim_type: ClaimType                # enum, see FR-PRED-2
    direction: Literal["above", "below"]
    threshold_pct: float                 # e.g. 2.0 means +2.0% vs reference close
    horizon_days: int                    # trading days; allowed: {3, 5, 10, 21}
    probability: float                   # 0.05 <= p <= 0.95 (no false certainty)
    reference_close: float               # close price on as_of date (auto-filled by system)
    evidence: list[EvidenceItem]         # min 2, max 6 items
    reasoning_summary: str               # <= 120 words
    agent_id: str                        # auto-filled
    prompt_version: str                  # auto-filled (hash)
    session_id: UUID                     # auto-filled
    as_of: date                          # auto-filled

class EvidenceItem(BaseModel):
    kind: Literal["technical", "fundamental", "news", "memory"]
    description: str                     # <= 40 words
    source_ref: str                      # indicator name / API record id / headline URL / reflection id
```

**FR-PRED-2 (P0).** `ClaimType` v1 supports exactly two types (deliberately narrow for clean resolution):
- `CLOSE_VS_REFERENCE`: "Ticker's close on the Nth trading day after as_of is above/below reference_close × (1 + threshold_pct/100)."
- `TOUCH_WITHIN_HORIZON`: "Ticker's close exceeds the threshold on *any* trading day within the horizon." (Resolved on first touch or at expiry.)

**FR-PRED-3 (P0).** Probability bounds [0.05, 0.95] are enforced by schema. Rationale: prevents degenerate 0/1 forecasts that break log loss and teach nothing about calibration.

**FR-PRED-4 (P0).** Each analyst SHALL commit **exactly one prediction per debated ticker** (the synthesizer commits one house prediction additionally). With K=5 tickers, a daily session yields 20 predictions (15 analyst + 5 house).

**FR-PRED-5 (P0).** Predictions are **immutable once committed** (append-only ledger). Revisions during the debate happen before commit; post-commit changes are forbidden at the database level (no UPDATE grant on the table for the application role; resolution data lives in a separate table).

### 8.3 Analyst Agents

**FR-AGENT-1 (P0).** Three analysts with disjoint tool access (specialization enforced by capability, not just prompt):

| Agent | Tools available | Forbidden |
|---|---|---|
| **Technical ("Tessa")** | `get_price_history`, `get_indicators`, `get_volume_profile`, `search_reflections` | News, fundamentals |
| **Fundamental ("Frank")** | `get_fundamentals`, `get_earnings_history`, `get_peer_comparison`, `search_reflections` | Price indicators, news |
| **Sentiment ("Sana")** | `get_company_news`, `get_news_sentiment_counts`, `search_reflections` | Indicators, fundamentals |

Named personas exist purely for dashboard charm; prompts forbid personality from overriding rigor.

**FR-AGENT-2 (P0).** Agent model: `claude-sonnet-4` class via Anthropic API with tool use; temperature 0.3 for propose/revise, 0.5 for rebuttal. Max 6 tool calls per agent per stage (cost control).

**FR-AGENT-3 (P0).** Full agent system prompts are specified in **Appendix A** and stored in `prompts/<agent>/<version>.md`; the prompt file's SHA-256 (first 12 hex chars) is the `prompt_version` recorded on every prediction.

**FR-AGENT-4 (P1).** Before proposing, each agent SHALL call `search_reflections(ticker, setup_description)` and receive up to 3 relevant post-mortems from its own past mistakes/successes (see §8.8). The prompt requires the agent to explicitly state whether retrieved reflections changed its estimate.

**FR-AGENT-5 (P0).** Hallucination guard: prompts require every quantitative claim in `reasoning_summary` to trace to an `evidence` item; the Critic's rubric (§8.5) penalizes unsupported numbers; a deterministic post-hoc checker flags any number in the summary not present in tool outputs (string/value matching with tolerance) and stores a `fabrication_flag`.

### 8.4 The Debate Protocol (state machine)

**FR-DEBATE-1 (P0).** Implemented as a LangGraph `StateGraph` with the following typed state and node sequence per ticker:

```
State: {
  ticker, as_of, market_packet,            # broker-prepared data bundle
  proposals: dict[agent_id, Proposal],
  rebuttals: dict[agent_id, list[Rebuttal]],
  revisions: dict[agent_id, Prediction],
  critic_scores: dict[agent_id, CriticScore],
  house_view: HousePrediction
}

Nodes: prepare_packet → propose(×3 parallel) → rebut(×3 parallel)
       → revise_and_commit(×3 parallel) → critique → synthesize → persist
```

**FR-DEBATE-2 (P0 — Propose).** Each analyst independently (no visibility of peers) produces a `Proposal`: a draft Prediction plus a thesis (≤ 200 words). Parallel execution via LangGraph fan-out.

**FR-DEBATE-3 (P0 — Rebut).** Each analyst receives the other two proposals and SHALL produce, for each peer, exactly one rebuttal targeting **the single weakest evidence item** in that peer's thesis: `{target_agent, target_evidence_ref, attack: str ≤ 80 words, severity: 1-5}`. Rebuttals must attack evidence or logic, never restate the rebutter's own thesis (Critic penalizes "ships passing in the night").

**FR-DEBATE-4 (P0 — Revise & Commit).** Each analyst receives the rebuttals aimed at it and SHALL output a final Prediction plus a `revision_note` declaring: which rebuttals it accepts/rejects and why, and the probability delta from its proposal (zero delta is allowed but must be defended). The final Prediction is committed to the ledger.

**FR-DEBATE-5 (P1).** Probability movement between propose and commit is stored (`p_initial`, `p_final`) enabling a dashboard metric: **persuadability** — how much each agent updates under cross-examination, and whether updating correlates with better outcomes.

**FR-DEBATE-6 (P0).** Per-debate budget caps: max 30 LLM calls, max 60s wall-clock per stage with one retry, hard $-cap per session configurable (default $1.50). Breach → debate aborted, partial results discarded, incident logged.

### 8.5 The Critic Agent

**FR-CRITIC-1 (P0).** After commits (and **before** any outcome is knowable), the Critic scores each analyst's full debate performance on a fixed rubric, each dimension 0–5 with mandatory one-sentence justification:

| Dimension | What it measures |
|---|---|
| `evidence_grounding` | Are claims traceable to cited tool outputs? Any fabricated numbers? |
| `logical_coherence` | Does the conclusion follow from the evidence? Internal contradictions? |
| `rebuttal_quality` | Did rebuttals attack the actual weakest point, with specificity? |
| `intellectual_honesty` | Did the agent acknowledge valid counterarguments and uncertainty? |
| `calibration_discipline` | Is the stated probability proportionate to evidence strength (not the direction's correctness)? |

**FR-CRITIC-2 (P0).** The Critic SHALL be prompted to judge **process only** — its prompt explicitly states it must not predict or consider whether the call will prove correct. Composite process score = weighted mean (weights in config; default equal).

**FR-CRITIC-3 (P1).** The Critic runs on a stronger model tier than analysts when budget allows (judge ≥ judged), with model id logged.

**FR-CRITIC-4 (P1 — the research payoff).** The Scoring Engine SHALL compute and the dashboard SHALL display the **process–outcome correlation**: Spearman correlation between composite critic scores and per-prediction Brier contributions, with bootstrap confidence intervals. This is the project's flagship research artifact: *does good reasoning predict good outcomes in noisy domains?*

**FR-CRITIC-5 (P2).** Critic drift audit: monthly, 10 random past debates are re-scored by the current Critic; score deltas beyond a threshold trigger a review flag (guards against silent rubric drift across model/prompt updates).

### 8.6 The Synthesizer & House View

**FR-SYNTH-1 (P0).** The house probability SHALL be computed **deterministically in Python** (not by an LLM): inverse-Brier weighted average of the three analyst probabilities for the aligned claim.

```
w_i = 1 / (rolling_brier_i + ε)         # ε = 0.05; window = last 60 resolved predictions
w_i ← w_i × sector_modifier_i           # P1: per-sector Brier if n ≥ 20 in sector
p_house = Σ(w_i · p_i) / Σ(w_i)
```

Cold start: equal weights until every agent has ≥ 20 resolved predictions.

**FR-SYNTH-2 (P0).** Claim alignment: analysts may commit different thresholds/horizons. The synthesizer designates the **modal claim** (most common threshold+horizon combo; ties broken toward the 5-day/2% canonical claim) and asks each non-aligned agent one follow-up to state its probability for the designated claim. The house prediction is committed on the aligned claim.

**FR-SYNTH-3 (P1).** An LLM narrative step produces a ≤ 150-word "house memo" for the dashboard, generated from the structured debate record; the memo is presentation-only and never feeds back into any scoring path.

**FR-SYNTH-4 (P1).** The house view is itself an agent in the ledger: it has its own Brier trend and calibration curve, and the dashboard's central claim is **house Brier ≤ best individual agent Brier** (the ensemble must earn its existence).

### 8.7 Outcome Ledger, Resolution & Scoring Engines

**FR-LEDGER-1 (P0).** Append-only Postgres tables (full DDL in §11). Application role has INSERT+SELECT only on `predictions`; resolutions live in `resolutions` (1:1, also append-only).

**FR-RESOLVE-1 (P0).** Nightly job (02:00 UTC) finds predictions whose horizon expired as of the latest completed trading day, fetches adjusted closes via the broker, and writes a resolution: `TRUE | FALSE | VOID` with `actual_value`, `resolved_at`, and a `resolution_detail` JSON (prices used, calendar math). VOID conditions: missing price, trading halt spanning > 50% of horizon, delisting, or data discrepancy > 0.5% between two sources (P1 dual-source check).

**FR-RESOLVE-2 (P0).** Resolution is idempotent and replayable: re-running the job never duplicates rows (unique constraint on `prediction_id`) and a `--recompute-into-experiment` flag allows full re-derivation into a fresh experiment namespace if a bug is found (the original ledger is never mutated).

**FR-SCORE-1 (P0).** Scoring Engine computes, as pure tested functions:
- **Brier**: `(p − o)²` per prediction; means per agent overall, per sector, per horizon, per claim type.
- **Log loss**: `−[o·ln p + (1−o)·ln(1−p)]` (bounded by FR-PRED-3's probability clamps).
- **Calibration**: 9 bins ([0.05–0.15) … [0.85–0.95]); per-bin empirical frequency; **ECE** = Σ (bin_n/N)·|conf − freq|; reliability-diagram data series.
- **Rolling windows**: trailing 30/60/90 resolved-prediction windows per agent (count-based, not calendar-based, for statistical stability).
- **Baselines (P0, non-negotiable)**: every agent metric is displayed alongside two baselines computed on the *identical claim set*: (a) coin-flip p=0.5, and (b) **base-rate forecaster** (historical frequency of the claim type/threshold/horizon being true, computed from 5y of universe history). *An agent that can't beat the base rate is honestly shown not beating it.*
- **Improvement metric (the headline)**: relative change in 30-window rolling Brier between the first and latest window, with a bootstrap 90% CI; shown for each agent and the house.

**FR-SCORE-2 (P1).** Statistical honesty requirements: every headline metric displays n; CIs via bootstrap (1,000 resamples); the dashboard shows "insufficient data" below n=30 rather than a number; overlapping-prediction correlation is disclosed in the methodology page (predictions on correlated tickers in the same week are not independent — documented, not hidden).

### 8.8 Self-Improvement Loop

Three mechanisms, shipped in this order:

**FR-IMPROVE-1 (P0 — Calibration-weighted ensembling).** As specified in FR-SYNTH-1. Improvement claim #1: the house view gets better as weights converge to empirical skill.

**FR-IMPROVE-2 (P1 — Reflection memory).** After each resolution batch, the Reflection Engine selects notable resolutions (|p − o| ≥ 0.4 → "surprises", and |p − o| ≤ 0.1 with extreme p → "vindications"; cap 10/night) and prompts the Critic to write a post-mortem per item:

```json
{
  "agent_id": "...", "prediction_id": "...",
  "setup_fingerprint": "high-RSI pullback into earnings, elevated news volume",
  "what_was_believed": "...", "what_happened": "...",
  "diagnosis": "over-weighted RSI divergence in a high-vol regime",
  "lesson": "in regimes with 20d realized vol > 35%, cap directional confidence at 0.65",
  "polarity": "mistake" | "vindication"
}
```
Embedded (`text-embedding` via API or pgvector + open model) and stored per-agent. At propose time, `search_reflections` retrieves top-3 by cosine similarity to the current setup description. **Guardrail:** retrieved lessons are advisory; prompts instruct agents that a lesson based on n=1 is weak evidence (prevents overfitting to anecdotes — and the Critic's rubric checks for slavish lesson-following).

**FR-IMPROVE-3 (P2 — Prompt evolution).** Monthly (or on-demand): distill an agent's accumulated mistake-polarity reflections into ≤ 5 candidate instruction amendments; a human (P2 persona) approves; a new prompt version is created; an A/B replay over a held-out historical window compares old vs new versions; the comparison report (Brier delta + CI) is stored in `experiments` and shown on the dashboard's "Evolution" page. **Prompts never auto-deploy without the A/B report — this is the safety story for self-modification.**

**FR-IMPROVE-4 (P1 — attribution).** Every prediction records `prompt_version`, `weights_snapshot`, and `reflections_used`, so any improvement is *attributable*: the dashboard can answer "what changed between window 1 and window 4?" with receipts.

### 8.9 Replay Mode (the demo engine)

**FR-REPLAY-1 (P0).** CLI: `aegis replay --start YYYY-MM-DD --end YYYY-MM-DD --universe sp20 --experiment <tag> [--blind] [--seed N]`. Iterates trading days; for each day constructs `DataBroker(as_of=day)`, runs the full session, then runs resolution/scoring for anything expiring that day — i.e., the loop interleaves prediction and resolution exactly as live mode would.

**FR-REPLAY-2 (P0).** Replay writes into an isolated `experiment_id` namespace; live mode uses the reserved experiment `live`. All metrics and charts are experiment-scoped.

**FR-REPLAY-3 (P0).** Determinism: cached data (FR-DATA-2), fixed seeds where applicable, temperature logged; an identical replay re-run must produce identical *data inputs* (LLM nondeterminism is acknowledged and disclosed; a `--record/--playback` mode for LLM responses is P2 for exact reproducibility).

**FR-REPLAY-4 (P0).** Cost projection: the CLI prints estimated LLM cost before starting (days × debates × measured avg tokens) and requires `--confirm` above a threshold.

### 8.10 Contamination & Lookahead Controls (interview-critical)

**FR-CONTAM-1 (P0).** *Lookahead bias*: structurally prevented by the DataBroker (FR-DATA-3) plus a CI test suite that attempts adversarial future-data access and asserts `LookaheadViolationError`.

**FR-CONTAM-2 (P1).** *Training-data contamination* (the LLM may "remember" historical outcomes): three mitigations, all disclosed in the methodology page:
1. **Recent-window preference**: default replay windows start after the model's training cutoff where feasible.
2. **Blind mode** (`--blind`): tickers are pseudonymized (AAPL → "EQUITY_07"), company names/aliases scrubbed from news text via NER + alias lists, absolute dates removed from packets (relative dates only). A blind-vs-named replay comparison on the same window quantifies the contamination effect — itself a publishable chart.
3. **Live forward ledger as ground truth**: the live ledger, accumulating in real time with timestamps, is the uncontaminated evidence base; replay is positioned as a development tool, live as the proof.

**FR-CONTAM-3 (P2).** *Reward-hacking audit*: a monthly script checks for degenerate strategies (e.g., an agent drifting all probabilities toward the base rate to farm Brier — detectable as collapsing probability variance with flat resolution skill, measured via resolution-discrimination index). Findings posted to the dashboard methodology page.

### 8.11 Dashboard (public, read-only)

**FR-DASH-1 (P0). Home / Scoreboard**: leaderboard (4 rows: Tessa, Frank, Sana, House) with rolling Brier (30-window), ECE, n resolved, sparkline trend, vs-baseline delta; the **Improvement Chart** (rolling Brier over time per agent, baselines as dashed lines) front and center; experiment selector (live / replay tags).

**FR-DASH-2 (P0). Session view**: per-day list of debates; each debate page renders the full protocol — proposals with evidence chips, rebuttal threads, revision notes with probability deltas, critic scorecards, house memo, and (once resolved) the outcome stamp.

**FR-DASH-3 (P1). Agent profile**: calibration reliability diagram, Brier by sector/horizon, persuadability metric, best & worst 5 calls with links to transcripts, current prompt version and version history, reflections feed.

**FR-DASH-4 (P1). Live debate viewer**: during a session run, agent turns stream to the page (Supabase Realtime on a `debate_events` table). This is the demo's emotional hook.

**FR-DASH-5 (P0). Methodology page**: scoring math, baselines, contamination disclosures, VOID rules, independence caveats, and the disclaimer. Written like a model card. *This page is itself a portfolio artifact.*

**FR-DASH-6 (P0). Disclaimer**: persistent footer on every page: "Aegis is an AI evaluation research project. Nothing here is investment advice. Predictions are experimental outputs of language-model agents and are frequently wrong — that's the point."

**FR-DASH-7 (P1). Process-vs-Outcome page**: scatter of critic composite score vs Brier contribution, Spearman ρ with CI, short write-up (FR-CRITIC-4).

### 8.12 Scheduling, Operations & Observability

**FR-OPS-1 (P0).** Live schedule (UTC): 21:30 daily-after-close session run (NYSE closes 20:00/21:00 UTC depending on DST; configurable), 02:00 resolution+scoring, 03:00 reflections. Runner: GitHub Actions cron (free, visible in repo) hitting a FastAPI endpoint or executing the CLI directly; Supabase pg_cron as P2 alternative.

**FR-OPS-2 (P0).** Every run writes a `runs` row: status, stage timings, token usage, $ cost, error payloads. A failed session retries once after 10 min, then alerts (email or Telegram bot — reuse your WhatsApp/Telegram API experience).

**FR-OPS-3 (P1).** Langfuse tracing on every LLM call: per-debate trace trees, token/cost dashboards, prompt-version tags. Demo-able as "production observability."

**FR-OPS-4 (P0).** Cost budget: hard monthly cap in config (default $40); the session runner checks month-to-date spend from `runs` before starting and skips with an alert if breached.

---

## 9. Non-Functional Requirements

| ID | Requirement |
|---|---|
| NFR-1 | Daily live session completes in < 15 min wall-clock for K=5 debates. |
| NFR-2 | Replay throughput ≥ 60 simulated trading days per hour (parallelism across debates permitted; across days forbidden — days are sequential because state evolves). |
| NFR-3 | Dashboard LCP < 2.5s on the scoreboard with 10k predictions (pre-aggregated `scores` tables; no client-side scoring math). |
| NFR-4 | All scoring functions are pure, typed, and ≥ 90% covered by unit tests including hand-computed golden cases. |
| NFR-5 | Python 3.12, ruff + mypy clean; TypeScript strict mode; CI on every push. |
| NFR-6 | Secrets only via env; repo ships `.env.example`; Supabase RLS: anon role is read-only on presentation views; service role confined to backend. |
| NFR-7 | Total infra cost target: $0 fixed (Supabase free tier, Vercel hobby, GH Actions) + LLM spend ≤ $40/mo live, ≤ $30 per full 120-day replay. |
| NFR-8 | A stranger can run `docker compose up` with their own keys and see a seeded demo in < 15 minutes (UC7). |

---

## 10. Tech Stack & Repository Structure

### 10.1 Stack decisions (with rationale you can defend in interviews)

| Layer | Choice | Why (and the alternative you rejected) |
|---|---|---|
| Agent orchestration | **LangGraph (Python)** | Typed state machines, native fan-out/fan-in for parallel propose/rebut, checkpointing. Rejected raw asyncio (reinventing graphs) and CrewAI (too much magic, weak control over state). Also: continuity with your Aidara stack story. |
| LLM | **Claude API (Sonnet class for analysts, stronger tier for Critic)** | Tool use + strict JSON reliability; judge ≥ judged principle for the Critic. |
| Backend service | **FastAPI** | Thin API for triggering runs + serving anything not directly queryable; OpenAPI for free. |
| Database | **Supabase Postgres + pgvector** | One service = ledger + vector memory + realtime streams + RLS-scoped public read access. Rejected separate vector DB (needless ops). Continuity with your existing Supabase experience. |
| Dashboard | **Next.js 14 (App Router) + Recharts + Tailwind + Supabase JS** | Your strongest frontend stack; Recharts handles reliability diagrams and rolling-window lines cleanly; Vercel hobby = $0. |
| Data | **yfinance + Finnhub + FMP free tiers**, Parquet cache | $0; cache makes replay deterministic and polite to rate limits. |
| Scheduling | **GitHub Actions cron** | $0, publicly auditable run history (a feature: outsiders can see the live ledger really runs daily). |
| Observability | **Langfuse** + structlog JSON logs | Free tier suffices; trace trees per debate are demo gold. |
| Packaging | **uv + Docker Compose** | Fast, modern, reproducible. |

### 10.2 Repository layout (monorepo)

```
aegis/
├── README.md                  # architecture diagram, demo GIF, quickstart, methodology link
├── docker-compose.yml         # postgres+pgvector, langfuse (optional), api
├── .github/workflows/
│   ├── ci.yml                 # ruff, mypy, pytest, tsc, build
│   └── live-session.yml       # cron: session, resolve, reflect
├── config/
│   ├── universe.yaml
│   ├── budget.yaml            # per-session $, monthly cap, model ids
│   └── scoring.yaml           # windows, bins, baseline definitions
├── prompts/
│   ├── technical/v1.md  v2.md ...
│   ├── fundamental/v1.md
│   ├── sentiment/v1.md
│   ├── critic/v1.md
│   └── synthesizer_memo/v1.md
├── apps/
│   ├── engine/                # Python package
│   │   ├── data/              # DataBroker, providers, parquet cache, indicators.py
│   │   ├── debate/            # langgraph graph, nodes, schemas (pydantic)
│   │   ├── agents/            # agent runners, tool registries, repair-retry loop
│   │   ├── ledger/            # repositories (insert-only), models
│   │   ├── resolve/           # resolution engine
│   │   ├── scoring/           # brier.py, calibration.py, windows.py, baselines.py  ← most-tested code
│   │   ├── reflect/           # post-mortem writer, embedder, retriever
│   │   ├── evolve/            # distillation + A/B harness
│   │   ├── replay/            # day loop, blind-mode scrubber
│   │   ├── api/               # FastAPI app
│   │   └── cli.py             # `aegis session|resolve|replay|evolve|seed`
│   └── dashboard/             # Next.js app
│       ├── app/(pages: scoreboard, sessions/[id], agents/[id], methodology, evolution)
│       ├── components/(ReliabilityDiagram, ImprovementChart, DebateThread, EvidenceChip...)
│       └── lib/supabase.ts
├── db/
│   ├── migrations/            # numbered SQL
│   └── views.sql              # presentation views for anon role
├── tests/
│   ├── unit/ (scoring golden cases, schema validation, broker lookahead tests)
│   ├── integration/ (one full debate against recorded fixtures)
│   └── adversarial/ (lookahead attempts, fabricated-number detector cases)
└── docs/
    ├── methodology.md         # source for the dashboard methodology page
    └── adr/                   # architecture decision records (ADR-001 ... )
```

ADRs to write (each one is an interview answer in file form): ADR-001 Why predictions are append-only; ADR-002 Why the synthesizer is deterministic; ADR-003 Why the Critic never sees outcomes; ADR-004 Point-in-time broker design; ADR-005 Contamination strategy; ADR-006 Why trading-day horizons, not calendar days.

---

## 11. Data Model (full DDL)

```sql
-- 001_core.sql
create extension if not exists vector;

create table experiments (
  id          text primary key,            -- 'live', 'replay-2026q1-blind', ...
  kind        text not null check (kind in ('live','replay')),
  config      jsonb not null,              -- universe, window, flags, seeds
  created_at  timestamptz not null default now()
);

create table agents (
  id          text primary key,            -- 'technical','fundamental','sentiment','house','critic'
  display_name text not null,
  created_at  timestamptz not null default now()
);

create table prompt_versions (
  id          text primary key,            -- sha256[:12]
  agent_id    text not null references agents(id),
  body        text not null,
  parent_id   text references prompt_versions(id),
  change_note text,
  created_at  timestamptz not null default now()
);

create table sessions (
  id          uuid primary key default gen_random_uuid(),
  experiment_id text not null references experiments(id),
  as_of       date not null,
  status      text not null check (status in ('running','complete','failed','aborted')),
  shortlist   jsonb not null,              -- tickers + screen scores (FR-DATA-7 receipts)
  cost_usd    numeric(8,4),
  started_at  timestamptz, finished_at timestamptz,
  unique (experiment_id, as_of)
);

create table debates (
  id          uuid primary key default gen_random_uuid(),
  session_id  uuid not null references sessions(id),
  ticker      text not null,
  state       jsonb not null,              -- full final graph state (transcript of record)
  unique (session_id, ticker)
);

create table debate_events (                -- realtime stream for the live viewer
  id          bigint generated always as identity primary key,
  debate_id   uuid not null references debates(id),
  seq         int not null,
  stage       text not null,               -- propose|rebut|revise|critique|synthesize
  agent_id    text references agents(id),
  payload     jsonb not null,
  created_at  timestamptz not null default now()
);

create table predictions (                  -- APPEND-ONLY (no UPDATE/DELETE grants)
  id          uuid primary key default gen_random_uuid(),
  debate_id   uuid not null references debates(id),
  session_id  uuid not null references sessions(id),
  experiment_id text not null references experiments(id),
  agent_id    text not null references agents(id),
  prompt_version text not null references prompt_versions(id),
  ticker      text not null,
  claim_type  text not null check (claim_type in ('CLOSE_VS_REFERENCE','TOUCH_WITHIN_HORIZON')),
  direction   text not null check (direction in ('above','below')),
  threshold_pct numeric(6,3) not null,
  horizon_days int not null check (horizon_days in (3,5,10,21)),
  probability numeric(4,3) not null check (probability between 0.05 and 0.95),
  p_initial   numeric(4,3),                -- pre-rebuttal (FR-DEBATE-5)
  reference_close numeric(12,4) not null,
  as_of       date not null,
  resolve_on  date not null,               -- precomputed via trading calendar
  evidence    jsonb not null,
  reasoning_summary text not null,
  reflections_used uuid[] not null default '{}',
  weights_snapshot jsonb,                  -- house predictions only (FR-IMPROVE-4)
  fabrication_flag boolean not null default false,
  created_at  timestamptz not null default now()
);
create index on predictions (experiment_id, agent_id, resolve_on);
create index on predictions (ticker, as_of);

create table resolutions (                  -- APPEND-ONLY, 1:1 with predictions
  prediction_id uuid primary key references predictions(id),
  outcome     text not null check (outcome in ('TRUE','FALSE','VOID')),
  actual_value numeric(12,4),
  resolution_detail jsonb not null,
  resolved_at timestamptz not null default now()
);

create table critic_scores (
  id          uuid primary key default gen_random_uuid(),
  debate_id   uuid not null references debates(id),
  agent_id    text not null references agents(id),
  critic_model text not null,
  rubric      jsonb not null,              -- 5 dims + justifications
  composite   numeric(4,3) not null,
  created_at  timestamptz not null default now(),
  unique (debate_id, agent_id)
);

create table reflections (
  id          uuid primary key default gen_random_uuid(),
  agent_id    text not null references agents(id),
  prediction_id uuid not null references predictions(id),
  experiment_id text not null references experiments(id),
  polarity    text not null check (polarity in ('mistake','vindication')),
  body        jsonb not null,              -- the post-mortem object (§8.8)
  embedding   vector(1024),
  created_at  timestamptz not null default now()
);
create index on reflections using hnsw (embedding vector_cosine_ops);

create table agent_scores (                 -- materialized by the scoring engine
  experiment_id text not null references experiments(id),
  agent_id    text not null references agents(id),
  window_kind text not null,               -- 'rolling30','rolling60','alltime','sector:<x>','horizon:<n>'
  as_of       date not null,
  n           int not null,
  brier       numeric(6,5),
  log_loss    numeric(8,5),
  ece         numeric(6,5),
  bins        jsonb,                       -- reliability diagram series
  vs_baseline_coin numeric(6,5),
  vs_baseline_baserate numeric(6,5),
  ci_low numeric(6,5), ci_high numeric(6,5),
  primary key (experiment_id, agent_id, window_kind, as_of)
);

create table runs (
  id uuid primary key default gen_random_uuid(),
  kind text not null,                       -- session|resolve|reflect|evolve|replay-day
  experiment_id text references experiments(id),
  status text not null, detail jsonb,
  tokens_in bigint, tokens_out bigint, cost_usd numeric(8,4),
  started_at timestamptz default now(), finished_at timestamptz
);

-- RLS sketch: enable on all tables; anon gets SELECT on presentation views only;
-- service_role bypasses; no role receives UPDATE/DELETE on predictions/resolutions.
```

---

## 12. API Specification (FastAPI, service-internal + a few public)

| Method & path | Auth | Purpose |
|---|---|---|
| `POST /runs/session` | service token | Trigger a session for `{as_of?, experiment_id}` (used by GH Actions). |
| `POST /runs/resolve` | service token | Trigger resolution+scoring batch. |
| `POST /runs/reflect` | service token | Trigger reflection batch. |
| `GET /healthz` | public | Liveness + last-run summary (uptime receipts for the README badge). |
| `GET /api/scoreboard?experiment=` | public (RLS view) | Pre-aggregated leaderboard payload. |
| `GET /api/debates/{id}` | public (RLS view) | Full debate transcript JSON. |
| `GET /api/agents/{id}/calibration?experiment=` | public | Reliability diagram + ECE series. |

(The dashboard reads mostly via Supabase views directly; the API exists for orchestration and the two or three composite payloads.)

---

## 13. Scoring Mathematics (normative)

For a resolved prediction with forecast probability *p* (of the claim being TRUE) and outcome *o* ∈ {0,1}:

- **Brier contribution**: B = (p − o)². Agent Brier over set S: mean of contributions. Reference points: always-0.5 forecaster → 0.25; perfect → 0; the **skill score** shown as `1 − B_agent / B_baserate`.
- **Log loss**: −[o ln p + (1−o) ln(1−p)], finite because p ∈ [0.05, 0.95].
- **ECE**: bins B₁…B₉ over [0.05,0.95]; ECE = Σᵢ (nᵢ/N) · |p̄ᵢ − fᵢ| where p̄ᵢ is mean forecast and fᵢ empirical frequency in bin i. VOIDs excluded everywhere.
- **Discrimination (P2)**: resolution-style decomposition (reliability − resolution + uncertainty) to detect base-rate farming (FR-CONTAM-3).
- **Improvement headline**: with rolling windows W₁ (first 30 resolved) and W_latest, report Δ% = (B_{W₁} − B_{W_latest}) / B_{W₁}, bootstrap 90% CI from per-prediction contributions. Claim "improvement" publicly only if CI excludes 0.

Golden test vectors (hand-computed) live in `tests/unit/test_scoring_golden.py` — e.g., p=0.7,o=1 → B=0.09, LL=0.35667; a 4-prediction calibration fixture with known ECE.

---

## 14. Build Plan (7 weeks, ~2h weekdays + weekends, alongside PS-II)

**Week 1 — Spine.** Repo scaffold, Docker, CI, Supabase project + migrations 001, DataBroker + parquet cache + indicators + lookahead test suite, universe config, Prediction schema + repair-retry loop. *Exit: a script commits one hand-built prediction and the resolver resolves it.*

**Week 2 — One real debate.** LangGraph graph with all nodes; Technical agent only (others stubbed with fixed-probability dummies); critic v1; deterministic synthesizer; full session persists end-to-end. *Exit: `aegis session --as-of 2026-06-09` produces a complete debate record in the DB.*

**Week 3 — Three agents + scoring (MVP gate).** Fundamental + Sentiment agents with their tool sets; scoring engine with golden tests; baselines; minimal dashboard (scoreboard + debate page, ugly is fine). *Exit: MVP demo — one live session viewable end-to-end. Start the live daily cron NOW so the forward ledger accumulates during weeks 4–7.*

**Week 4 — Replay.** Replay harness, experiment namespaces, cost projector; run first 60-day replay; improvement chart v1 on real replay data; fix everything this exposes (it will expose a lot — budgeted).

**Week 5 — Self-improvement.** Calibration weighting goes live in the synthesizer; reflection engine (write + retrieve); persuadability metric; re-run the 60-day replay with reflections on vs off → first A/B artifact.

**Week 6 — Dashboard polish + research pages.** Live debate viewer (Realtime), agent profiles with reliability diagrams, methodology page, process-vs-outcome page, README with GIF, seed script for UC7.

**Week 7 — Hardening + the write-up.** Blind-mode scrubber + blind-vs-named comparison run; Langfuse wiring; failure alerting; 120-day flagship replay for the headline chart; blog post ("I built agents that keep score on themselves") + LinkedIn thread; ADRs finalized.

**Definition of Done for v1.0:** all P0 + P1 FRs shipped; live ledger ≥ 30 days old; flagship replay chart published with CI; methodology page complete; a stranger can boot it locally.

---

## 15. Risks & Mitigations

| # | Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|---|
| R1 | No measurable improvement appears (markets are noisy; effect sizes small) | **High** | High | This is why the product is framed as *evaluation research*: a rigorous null result with CIs is still an impressive artifact ("here's how I measured it and what I found"). Also: improvement mechanism #1 (weighting) mathematically guarantees house ≥ average-agent in expectation; lean on house-vs-individuals as the safe headline. |
| R2 | Free API rate limits / yfinance breakage | Medium | Medium | Parquet cache, dual-source fallback, nightly retry, VOID rules. |
| R3 | LLM cost overrun in replay | Medium | Medium | FR-REPLAY-4 cost gate, K=5 shortlist, token caps, Haiku-class models for rebut stage if needed. |
| R4 | Agents converge (correlation > 0.7, debate becomes theater) | Medium | High | Disjoint tools (capability separation), G2 monitored on dashboard; if breached, sharpen tool exclusivity and rebuttal prompts. |
| R5 | Contamination undermines replay credibility | Medium | High | FR-CONTAM-2 trio; lead demos with the live ledger; publish the blind-vs-named delta proactively. |
| R6 | Critic scores are noisy/inconsistent | Medium | Medium | Fixed rubric with anchored examples in the prompt; FR-CRITIC-5 drift audit; report inter-temporal consistency. |
| R7 | Scope creep kills the schedule | High | High | The non-goals list (§4.2) is a contract; P2 items only after v1.0 ships. |
| R8 | Regulatory/ethical misread ("is this financial advice?") | Low | High | No execution, no advice, persistent disclaimer, methodology framing, no return headlines. |
| R9 | Schedule conflicts with PS-II finals & graduation | High | Medium | Weeks 1–3 are the irreducible MVP; weeks 4–7 each end in a shippable increment, so the project is demo-able even if truncated. |

---

## 16. Future Roadmap (post-v1, explicitly out of scope now)

Multi-asset universes (crypto = 24/7 resolution, faster feedback loops); regime-detection layer feeding agent context; tournament mode (community-submitted agent prompts compete on the public ledger); fine-tuned small-model analyst distilled from the reflection corpus; richer claim types (earnings beats, volatility claims); Monte-Carlo significance testing against synthetic null forecasters.

---

## Appendix A — Agent System Prompts (v1, abridged to full operative text)

### A.1 Technical Analyst ("Tessa") — prompts/technical/v1.md

```
You are Tessa, the technical analyst on the Aegis research desk. You analyze ONLY
price, volume, and derived indicators. You have no access to news or fundamentals
and must never speculate about them.

Your job in the PROPOSE stage:
1. Call your tools to retrieve indicators and price history for the assigned ticker
   as of the given date. You may make at most 6 tool calls.
2. Call search_reflections with a one-line description of the current setup. If
   reflections return, state explicitly whether each one changes your estimate and why.
   A lesson learned from a single past case is weak evidence; weight it accordingly.
3. Form a thesis (max 200 words) and a draft prediction conforming EXACTLY to the
   Prediction schema. Every number you cite must come from a tool result.

Calibration rules you must follow:
- Your probability is a statement of frequency: of 100 situations that look exactly
  like this to you, in how many does the claim come true?
- Strong confluence of independent signals justifies 0.70–0.85. A single indicator,
  however dramatic, rarely justifies more than 0.65.
- High realized volatility widens outcome distributions: reduce confidence, do not
  raise it.
- You may not output probabilities below 0.05 or above 0.95.

In the REBUT stage you will receive two peer theses. For each, identify the SINGLE
weakest evidence item and attack it specifically (max 80 words, severity 1–5).
Attacks must target their evidence or logic — restating your own thesis scores zero.

In the REVISE stage you will receive attacks on your thesis. For each: accept or
reject with one sentence of justification. Then commit your final prediction. If
your probability did not move, defend why the attacks carried no information.

You are scored on calibration over hundreds of predictions, not on bravado. An
honest 0.55 that resolves well repeatedly beats a heroic 0.90 that fails.
```

### A.2 Fundamental Analyst ("Frank") — differences from A.1 only

Tools: fundamentals, earnings history, peer comparison. Added rules: anchor on valuation vs peers and earnings trajectory; explicitly state the horizon mismatch problem ("fundamentals move slowly — justify why your signal binds within ≤ 21 trading days, or lower your confidence"); forbidden from inferring price momentum.

### A.3 Sentiment Analyst ("Sana") — differences from A.1 only

Tools: company news, sentiment counts. Added rules: distinguish *new* information from *recycled* coverage (cite publication timestamps); weight primary sources (filings, company statements) over commentary; explicit guard: "volume of coverage is not direction of price — justify the transmission mechanism"; forbidden from citing price levels.

### A.4 Critic — prompts/critic/v1.md (operative core)

```
You are the Critic on the Aegis research desk. You will read the complete transcript
of one debate: three proposals, all rebuttals, all revision notes, and the final
committed predictions.

You evaluate the QUALITY OF REASONING ONLY. You must not consider, estimate, or
mention whether any prediction will prove correct. You are scoring the process as
it stood at commit time.

Score each analyst on five dimensions, 0–5, each with exactly one sentence of
justification citing specific transcript content:
1. evidence_grounding — every quantitative claim traces to a cited tool result;
   any unsupported number caps this score at 2.
2. logical_coherence — conclusion follows from stated evidence; contradictions
   between thesis and probability cap this at 2.
3. rebuttal_quality — attacks the genuinely weakest point with specificity;
   generic or self-restating rebuttals score ≤ 1.
4. intellectual_honesty — acknowledges valid attacks, updates or defends with
   reasons; dismissing a valid attack without argument caps this at 2.
5. calibration_discipline — probability is proportionate to evidence strength;
   judge the proportionality, never the direction.

Anchors: 5 = would pass review at a rigorous research desk; 3 = competent with a
notable lapse; 1 = systematically flawed. Output strictly as the CriticScore JSON
schema. Be specific enough that the analyst could improve from your justification
alone.
```

### A.5 Reflection writer — one-shot prompt sketch

Given (prediction, debate excerpt, resolution): produce the post-mortem JSON of §8.8. Rule: the `lesson` must be stated as a *conditional operating rule* ("when X regime, do Y"), not a vague aspiration; the `setup_fingerprint` must be retrievable-by-similarity (concrete regime/indicator/news features, no ticker names — keeps reflections transferable and blind-mode-safe).

---

## Appendix B — Example Debate (compressed illustrative transcript)

> **Session 2026-06-09 · NVDA · shortlisted (news z=2.4, |ret|=3.1%)**
> **Tessa (propose):** RSI-14 at 71 with price 2.1% above upper Bollinger; 20d vol 38%. Claim: CLOSE_VS_REFERENCE, below −1.5%, 5d, **p=0.62**. Evidence: [RSI overbought, BB extension, vol regime]. Reflections retrieved: 1 ("overbought-in-uptrend fades fail when volume confirms") → acknowledged, p reduced from 0.66.
> **Frank (propose):** Forward P/E 31 vs peer median 24, but EPS revisions +8% in 30d. Claim: above +1.0%, 10d, **p=0.58**.
> **Sana (propose):** 14 fresh headlines on datacenter order; 3 primary-source. Claim: above +2.0%, 5d, **p=0.66**.
> **Tessa → Sana (rebut, sev 4):** "11 of 14 headlines recycle one announcement — your evidence item 'broad coverage' double-counts a single event."
> **Sana (revise):** Accepts; p 0.66 → 0.61. **Frank (revise):** rejects Tessa's vol attack ("valuation thesis is horizon-robust"), p unchanged — defended.
> **Critic:** Tessa 4.2 (top: rebuttal_quality 5), Sana 3.4 (evidence_grounding 3: recycled-count unverified before attack), Frank 3.8 (intellectual_honesty 4).
> **House (weights T .38 / F .29 / S .33):** aligned claim above +2.0% 5d, **p=0.41** → committed.
> **Resolution (2026-06-16):** close +0.7% → Sana FALSE (B=0.372), House FALSE on aligned claim (B=0.168), Tessa's below-claim FALSE (B=0.384), Frank pending (10d). Reflections queued: Tessa (mistake), Sana (mistake).

---

## Appendix C — Resume Bullets & Interview Q&A Bank

**Resume bullets (pick 2):**
- "Built Aegis, a self-improving multi-agent research platform (LangGraph, Claude API, Supabase/pgvector, Next.js): adversarial analyst agents commit schema-validated probabilistic forecasts to an append-only ledger; automated resolution and Brier/ECE scoring drive calibration-weighted ensembling and retrieval-based reflection memory."
- "Demonstrated X% rolling-Brier improvement (90% bootstrap CI) over 120 simulated trading days via point-in-time replay with lookahead-proof data brokering and contamination-controlled blind-ticker evaluation; maintained a 60+ day live forward ledger with automated daily runs."

**Q&A bank (the questions a good interviewer will ask, and your prepared lines):**
1. *"How do you know it actually improves?"* → Rolling-window Brier with bootstrap CIs vs two baselines on identical claim sets; attribution via prompt_version/weights/reflections recorded per prediction; live forward ledger as uncontaminated evidence.
2. *"Backtests are contaminated by training data."* → Agreed; that's why blind mode exists and why I quantified the blind-vs-named delta instead of hiding it; the live ledger is the real claim.
3. *"Why doesn't an LLM compute the house view?"* → Determinism, auditability, and it's just a weighted mean — using an LLM there would be sampling noise cosplaying as judgment.
4. *"Why score process separately from outcomes?"* → In high-noise domains outcome signal is slow and luck-dominated; process scores are immediate, and measuring their correlation with outcomes is itself the research question (process-reward vs outcome-reward).
5. *"What stops reward hacking, like probability-shrinking to farm Brier?"* → Discrimination decomposition monitoring + variance-collapse audit; and the base-rate baseline means a shrinker shows zero skill score.
6. *"What was the hardest bug?"* → (You'll have a real answer by week 4 — replay always finds one. Log candidates as you go.)

---

## Appendix D — Disclaimer (verbatim, all surfaces)

> Aegis is an AI-evaluation research project. It does not execute trades, manage assets, or provide investment, legal, or tax advice. All predictions are experimental outputs of language-model agents, are frequently wrong, and are published solely to measure and improve machine reasoning. Do not make financial decisions based on anything shown here.

— **End of PRD v1.0** —
