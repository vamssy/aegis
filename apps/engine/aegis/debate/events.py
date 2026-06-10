"""Debate event stream for the live viewer (FR-DASH-4). The DB sink creates the
debates row up-front so events can reference it; the persist node finalizes the
transcript-of-record once at the end."""

from __future__ import annotations

from typing import Any, Protocol
from uuid import UUID

from aegis.ledger.repos import Repos


class EventSink(Protocol):
    debate_id: UUID | None

    def emit(self, stage: str, agent_id: str | None, payload: dict[str, Any]) -> None: ...


class NullEventSink:
    debate_id: UUID | None = None

    def emit(self, stage: str, agent_id: str | None, payload: dict[str, Any]) -> None:
        return


class DbEventSink:
    def __init__(self, repos: Repos, session_id: UUID, ticker: str) -> None:
        self._repos = repos
        self._seq = 0
        self.debate_id: UUID | None = repos.debates.insert(
            session_id, ticker, {"status": "running"}
        )

    def emit(self, stage: str, agent_id: str | None, payload: dict[str, Any]) -> None:
        assert self.debate_id is not None
        self._seq += 1
        self._repos.debate_events.insert(self.debate_id, self._seq, stage, agent_id, payload)
