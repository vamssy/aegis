"""Domain exceptions."""

from __future__ import annotations

from datetime import date


class AegisError(Exception):
    """Base for all domain errors."""


class LookaheadViolationError(AegisError):
    """Raised when any code requests data beyond the broker's as_of date (FR-DATA-3)."""

    def __init__(self, requested: date, as_of: date, context: str = "") -> None:
        self.requested = requested
        self.as_of = as_of
        msg = f"lookahead violation: requested {requested} but as_of is {as_of}"
        if context:
            msg += f" ({context})"
        super().__init__(msg)


class BudgetExceededError(AegisError):
    """Raised when a cost/call cap is breached (FR-DEBATE-6, FR-OPS-4)."""


class SchemaRepairExhaustedError(AegisError):
    """Raised when agent output fails validation after all repair retries (FR-PRED-1)."""


class DebateAbortedError(AegisError):
    """Raised when a debate cannot proceed (budget breach, too few proposals)."""


class ToolAccessError(AegisError):
    """Raised when an agent calls a tool outside its allowlist (FR-AGENT-1)."""


class DataUnavailableError(AegisError):
    """Raised when a provider cannot supply required data."""
