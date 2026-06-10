# ADR-001: Predictions are append-only

**Status:** accepted

## Context
The entire value of an outcome ledger is that nobody — including the system
itself — can quietly rewrite history. Any mutation path invites "fixing" bad
calls after the fact and destroys the credibility of every downstream metric.

## Decision
`predictions` and `resolutions` are append-only, enforced at three layers:
1. **Repository layer:** no update methods exist.
2. **Database layer:** the application role (`aegis_app`) receives only
   INSERT+SELECT on both tables; UPDATE/DELETE are revoked.
3. **Test layer:** an adversarial test connects as the application role,
   attempts UPDATE and DELETE, and asserts `InsufficientPrivilege`.

Resolutions live in a separate 1:1 table so resolving a prediction never touches
the prediction row. If a resolution bug is ever found, the fix is re-derivation
into a fresh experiment namespace (`--recompute-into-experiment`); the original
rows are never mutated.

## Consequences
Corrections are additive and auditable. Storage grows monotonically (fine at
this scale). Schema migrations on those tables require care.
