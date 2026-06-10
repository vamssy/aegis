# Aegis — Agents that keep score

A self-improving multi-agent equity research platform. Three specialist analyst
agents — **Graham** (technical), **Buffett** (fundamental), **Lynch** (sentiment) —
independently form theses, debate each other through a structured
**Propose → Rebut → Revise → Commit** protocol, and are forced to commit
**falsifiable, time-bound, probabilistic predictions** to an append-only ledger.
A **Critic** scores the quality of their reasoning before any outcome is
knowable. A resolution engine verifies every prediction against market data when
its horizon expires, and a scoring engine tracks per-agent Brier scores,
calibration curves, and log loss over time.
<img width="1512" height="855" alt="image" src="https://github.com/user-attachments/assets/d8286e00-1555-4aa8-9a9e-445876e72f6f" />

The system closes the loop three ways:

1. **Calibration-weighted ensembling** — the "house view" weights each agent by
   its rolling empirical accuracy (deterministic inverse-Brier weights, not an LLM).
2. **Reflection memory** — critic-authored post-mortems on resolved predictions
   are embedded and retrieved by agents facing similar setups.
3. **Prompt evolution** — accumulated post-mortems are distilled into versioned
   prompt amendments whose effect is measured with a before/after A/B replay.
   Nothing auto-deploys without the A/B report.

> **Aegis is a research and evaluation platform, not a trading system.** It
> executes no trades, manages no money, and gives no financial advice. Its
> pitch is calibration improvement, not profit.

## Quickstart (no API keys needed)

```bash
git clone <repo> && cd aegis
cp .env.example .env
docker compose --profile demo up
# → http://localhost:3000  (dashboard, seeded with a 120-day mock replay)
```

Without an `ANTHROPIC_API_KEY`, Aegis runs in **mock mode**: deterministic
synthetic market data and a deterministic mock LLM exercise the entire real
pipeline — debate graph, schema validation, ledger, resolution, scoring,
reflections — at $0. Every chart on the dashboard is computed by the real
scoring engine over the real ledger; only the data sources are synthetic, and
they are labeled as such.

Add keys to `.env` (`ANTHROPIC_API_KEY`, optional `FINNHUB_API_KEY`/`FMP_API_KEY`)
and set `AEGIS_LLM_PROVIDER=anthropic` to run real sessions on real market data.

## Local development

```bash
uv sync --all-groups          # Python 3.12 env
docker compose up -d db       # postgres + pgvector on :5434
uv run aegis migrate
uv run aegis seed --days 120 --experiment demo-replay   # $0 mock demo data
uv run pytest -q              # 137 tests; scoring engine has hand-computed goldens

cd apps/dashboard && npm install && npm run dev   # dashboard on :3000
```

## CLI

```bash
aegis session --as-of 2026-06-09            # one full debate session
aegis resolve                                # resolve expired predictions + materialize scores
aegis reflect                                # critic post-mortems on notable resolutions
aegis replay --start 2026-01-02 --end 2026-05-29 --experiment replay-q1 [--blind]
aegis evolve --agent technical --experiment demo-replay --tag t1 \
             --window-start 2026-03-02 --window-end 2026-04-30
aegis audit --experiment demo-replay         # process-outcome ρ, reward-hacking, critic drift
aegis seed --days 120 --experiment demo-replay --reset
```

Replay prints a cost projection up front and requires `--confirm` above a
configurable threshold (FR-REPLAY-4). Mock replays are free and deterministic.

## Architecture

```
            ┌──────────────────────────────────────────────┐
            │                 SCHEDULER                    │
            │       (GitHub Actions cron, inert until      │
            │        AEGIS_LIVE_ENABLED=true)              │
            └───────┬──────────────────────────┬───────────┘
                    │ 21:30 UTC session        │ 02:00 resolve · 03:00 reflect
                    ▼                          ▼
┌─────────────────────────────────────────┐   ┌─────────────────────────┐
│        DEBATE ENGINE (LangGraph)        │   │   RESOLUTION ENGINE     │
│  propose×3 ∥ → rebut×3 ∥ → revise×3 ∥   │   │   + SCORING ENGINE      │
│  → critic → deterministic synthesizer   │   │   Brier · ECE · windows │
└────────────────────┬────────────────────┘   └────────────┬────────────┘
                     │                                     │
        ┌────────────▼─────────────────────────────────────▼───────────┐
        │           POSTGRES + pgvector (append-only ledger)           │
        │  sessions · debates · predictions · resolutions · scores ·   │
        │  reflections · prompt_versions · experiments · runs          │
        └────────────┬──────────────────────────────┬──────────────────┘
                     │                              │
        ┌────────────▼────────────┐    ┌────────────▼────────────┐
        │   NEXT.JS DASHBOARD     │    │  REFLECTION ENGINE      │
        │  scoreboard · debates   │    │  post-mortems → embed   │
        │  calibration · research │    │  → retrieve at propose  │
        └─────────────────────────┘    └─────────────────────────┘
```

The single most important architectural rule: **every data access flows through
a `DataBroker` constructed with an `as_of` date** that makes lookahead
structurally impossible ([ADR-004](docs/adr/ADR-004-point-in-time-broker.md)).
An adversarial test suite attacks it from every public method.

## Repository map

```
apps/engine/aegis/       Python engine
  core/                  trading calendar, types, errors
  data/                  DataBroker, providers (yfinance/Finnhub/synthetic), indicators, screen
  debate/                LangGraph protocol, schemas, deterministic synthesizer, session
  agents/                tool registry (capability separation), runner (repair-retry), fabrication checker
  llm/                   LLMClient protocol, Anthropic client, deterministic mock, cost tracker
  ledger/                migrations runner, append-only repositories
  resolve/  scoring/     resolution rules; Brier/ECE/windows/baselines/bootstrap/audits (most-tested code)
  reflect/  evolve/      reflection memory; prompt distillation + A/B harness
  replay/                day-by-day harness, blind-mode scrubber, cost projection
  api/  cli.py           FastAPI service; Typer CLI
apps/dashboard/          Next.js 14 dashboard (reads db/views.sql presentation views)
db/                      numbered SQL migrations + presentation views (Supabase-portable)
prompts/                 versioned agent system prompts (sha256[:12] = prompt_version)
docs/                    methodology (model card) + ADRs
tests/                   unit goldens · integration (full sessions/replays) · adversarial
```

## The honest parts (read these before being impressed)

- **Methodology:** [docs/methodology.md](docs/methodology.md) — baselines,
  VOID rules, bootstrap CIs, the "claim improvement only if the CI excludes 0"
  rule, and independence caveats.
- **Contamination:** replays can be contaminated by LLM training data. Blind
  mode measures the effect; the live forward ledger is the real evidence
  ([ADR-005](docs/adr/ADR-005-contamination-strategy.md)).
- **ADRs:** [docs/adr/](docs/adr) — append-only ledger, deterministic
  synthesizer, outcome-blind critic, point-in-time broker, trading-day horizons.

## Disclaimer

> Aegis is an AI-evaluation research project. It does not execute trades, manage
> assets, or provide investment, legal, or tax advice. All predictions are
> experimental outputs of language-model agents, are frequently wrong, and are
> published solely to measure and improve machine reasoning. Do not make
> financial decisions based on anything shown here.
