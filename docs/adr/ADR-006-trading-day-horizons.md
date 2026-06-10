# ADR-006: Horizons are trading days, not calendar days

**Status:** accepted

## Context
"5 days" spanning a long weekend is a different bet than "5 days" mid-week.
Calendar-day horizons make claims unequal across the week and corrupt base-rate
comparisons; resolution math around holidays becomes guesswork.

## Decision
All horizons are NYSE trading days. A single `TradingCalendar` (wrapping
`pandas_market_calendars`) owns every piece of trading-day arithmetic:
`add_trading_days`, `prev_trading_day`, `latest_completed`, day enumeration for
replay and resolution windows. `resolve_on` is precomputed at commit time via
this calendar and stored on the prediction. Golden tests pin behavior across
July 4th, Thanksgiving, and year-end.

## Consequences
Sessions are skipped on holidays automatically; every claim with horizon N spans
exactly N market opportunities; base rates computed on trading-day series align
with claim semantics. The cost is a hard dependency on exchange-calendar data,
isolated in one class.
