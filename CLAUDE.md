# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

Aegis is a **research and evaluation platform, not a trading system** — it executes no trades, manages no money, and gives no financial advice. Its purpose is to measure and improve the *calibration* of LLM reasoning. Three analyst agents — **Graham** (technical), **Buffett** (fundamental), **Lynch** (sentiment) — debate and commit falsifiable, time-bound probabilistic predictions to an append-only ledger; a **Critic** scores reasoning quality before any outcome is known; a deterministic **synthesizer** ("house view") ensembles them. A resolution engine verifies predictions against market data at horizon expiry, and a scoring engine tracks Brier / log loss / calibration over time.

## Commands

The Python package lives at `apps/engine/aegis` but the project (pyproject.toml, tests, docker-compose) is rooted at the repo top level. Run all `uv`/`pytest` commands from the repo root.

```bash
# Python env (3.12) — installs dev + optional groups
uv sync --all-groups

# Database (postgres + pgvector on host port 5434)
docker compose up -d db
uv run aegis migrate
uv run aegis seed --days 120 --experiment demo-replay   # $0 deterministic mock demo data

# Tests
uv run pytest -q                         # full suite (~137 tests)
uv run pytest tests/path::test_name      # a single test
uv run pytest -m "not db and not network and not anthropic"   # skip tests needing infra/keys

# Lint / types (config in pyproject.toml; ruff line-length 100, mypy strict-ish)
uv run ruff check apps/engine tests
uv run mypy

# Dashboard (Next.js 14, separate npm project)
cd apps/dashboard && npm install && npm run dev   # :3000
npm run typecheck                                 # tsc --noEmit

# Full demo stack (no API keys needed)
docker compose --profile demo up    # → http://localhost:3000
```

### CLI (`aegis ...`, defined in `apps/engine/aegis/cli.py`)

- `aegis session --as-of YYYY-MM-DD` — one full debate session
- `aegis resolve` — resolve expired predictions + materialize scores
- `aegis reflect` — critic post-mortems on notable resolutions
- `aegis replay --start ... --end ... --experiment ... [--blind]` — day-by-day backtest. Prints a cost projection up front and requires `--confirm` above a threshold; `--blind` scrubs contamination. Mock replays are free.
- `aegis evolve --agent <role> --experiment ... --tag ... --window-start ... --window-end ...` — distill post-mortems into a prompt amendment + A/B replay report. Nothing auto-deploys.
- `aegis audit --experiment ...` — process-outcome correlation, reward-hacking checks, critic drift
- `aegis seed`, `aegis migrate`

### pytest markers

Tests are gated by markers (see `pyproject.toml`): `db` (needs postgres), `network` (outbound access), `anthropic` (needs `ANTHROPIC_API_KEY`), `fastembed` (needs the `embed` extra + model download). Default local runs use the mock LLM and synthetic data, so most tests run with no keys.

## Architecture — the load-bearing rules

These constraints are the point of the project; preserve them. Each has an ADR in `docs/adr/`.

1. **Point-in-time `DataBroker` (ADR-004).** *The single most important rule.* Every market-data access flows through a `DataBroker` constructed with an `as_of` date that makes lookahead structurally impossible. Indicators are computed on the filtered series, not filtered after computation. An adversarial test suite attacks every public method — do not add a data path that bypasses the broker or accepts dates beyond `as_of`.

2. **Append-only ledger (ADR-001).** Predictions and resolutions are immutable; the DB role has no UPDATE/DELETE grants. Corrections are additive (new rows / new experiments), never edits.

3. **Outcome-blind Critic (ADR-003).** The Critic scores reasoning quality *before* any outcome is knowable. Never give critic code paths access to resolutions or future data — that would enable reward hacking.

4. **Deterministic synthesizer (ADR-002).** The "house view" is deterministic inverse-Brier (calibration-weighted) averaging, **not** an LLM call. Keep it deterministic and reproducible.

5. **Trading-day horizons (ADR-006)** and **contamination strategy (ADR-005).** Horizons are in trading days via the market calendar. Replays on historical data may be contaminated by LLM training data; `--blind` measures the effect, but the live forward ledger is the real evidence.

## Code layout

```
apps/engine/aegis/
  core/        trading calendar, types, errors
  data/        DataBroker, providers (yfinance/Finnhub/synthetic), indicators, screen
  debate/      LangGraph protocol (propose×3 ∥ → rebut×3 ∥ → revise×3 ∥ → critic → synthesizer), schemas, session
  agents/      tool registry (capability separation), runner (repair-retry), fabrication checker
  llm/         LLMClient protocol, Anthropic client, deterministic mock, cost tracker
  ledger/      migrations runner, append-only repositories
  resolve/     resolution rules
  scoring/     Brier/ECE/windows/baselines/bootstrap/audits — most-tested code; has hand-computed goldens
  reflect/     reflection memory (post-mortems → embed → retrieve at propose time)
  evolve/      prompt distillation + A/B harness
  replay/      day-by-day harness, blind-mode scrubber, cost projection
  api/         FastAPI service (POST /runs/* gated by AEGIS_SERVICE_TOKEN)
  cli.py       Typer CLI
apps/dashboard/  Next.js 14 dashboard — reads presentation views from db/views.sql
db/              numbered SQL migrations + presentation views (Supabase-portable)
prompts/         versioned agent system prompts; sha256[:12] of the file = its prompt_version
docs/            methodology.md (model card) + ADRs
tests/           unit goldens · integration (full sessions/replays) · adversarial (attacks the broker)
```

## Conventions

- **Provider selection is env-gated.** `AEGIS_LLM_PROVIDER=mock` (default, $0, deterministic) vs `anthropic`. `AEGIS_EMBEDDER=hash` (default, no download) vs `fastembed`. The mock provider exercises the *entire real pipeline* — debate graph, schema validation, ledger, resolution, scoring — so prefer it for development and tests.
- **Prompt versioning:** a prompt's version is `sha256(file)[:12]`. Editing a prompt in `prompts/` produces a new version; evolution writes amendments rather than overwriting.
- **The dashboard does not query tables directly** — it reads presentation views defined in `db/views.sql`. Add a view when the UI needs new data.
- **Methodology guardrail (`docs/methodology.md`):** claim an improvement only when its bootstrap CI excludes 0. Respect VOID rules and the documented independence caveats.
- `ruff` ignores `E501` and `RUF001-003` (math symbols ×, −, ρ are intentional in code/docs).
