"""Reflection retrieval (FR-AGENT-4): top-3 cosine matches from the agent's own
past post-mortems, experiment-scoped (replay never reads live memories)."""

from __future__ import annotations

from typing import Any

from aegis.agents.tools import ReflectionSearchFn
from aegis.ledger.repos import Repos
from aegis.reflect.embedder import Embedder


def make_reflection_search(
    repos: Repos,
    embedder: Embedder,
    experiment_id: str,
    k: int = 3,
) -> ReflectionSearchFn:
    def search(agent_id: str, query: str) -> list[dict[str, Any]]:
        if not query.strip():
            return []
        matches = repos.reflections.search(
            agent_id, experiment_id, embedder.embed(query), k=k
        )
        out = []
        for m in matches:
            body = m["body"] or {}
            out.append(
                {
                    "id": str(m["id"]),
                    "polarity": m["polarity"],
                    "setup_fingerprint": body.get("setup_fingerprint", ""),
                    "diagnosis": body.get("diagnosis", ""),
                    "lesson": body.get("lesson", ""),
                    "similarity": round(float(m["similarity"]), 4),
                }
            )
        return out

    return search
