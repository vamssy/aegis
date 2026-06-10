"""Reflection engine (FR-IMPROVE-2): critic-authored post-mortems on notable
resolutions, embedded and stored per-agent for retrieval at propose time."""

from __future__ import annotations

import json
import re
from datetime import date
from typing import Any

import structlog

from aegis.core.types import HOUSE_ID, Stage
from aegis.data.broker import DataBroker
from aegis.ledger.repos import Repos
from aegis.llm.base import LLMCallMeta, LLMClient, LLMRequest, Message
from aegis.reflect.embedder import Embedder
from aegis.reflect.selector import select_notable
from aegis.agents.runner import extract_json

log = structlog.get_logger()


def _strip_tickers(text: str, tickers: list[str]) -> str:
    """Fingerprints must be ticker-free (blind-mode safe, transferable)."""
    for ticker in tickers:
        text = re.sub(rf"\b{re.escape(ticker)}\b", "the name", text, flags=re.IGNORECASE)
    return text


def embedding_text(body: dict[str, Any]) -> str:
    return " | ".join(
        str(body.get(k, "")) for k in ("setup_fingerprint", "diagnosis", "lesson")
    )


class ReflectionEngine:
    def __init__(
        self,
        repos: Repos,
        llm: LLMClient,
        embedder: Embedder,
        reflection_prompt: str,
        scoring_config: dict[str, Any],
        budget_config: dict[str, Any],
        universe: list[str],
        reflect_model: str,
        seed: int = 42,
    ) -> None:
        self._repos = repos
        self._llm = llm
        self._embedder = embedder
        self._prompt = reflection_prompt
        self._cfg = scoring_config.get("reflection", {})
        self._universe = universe
        self._model = reflect_model
        self._seed = seed

    def _unreflected(self, experiment_id: str) -> list[dict[str, Any]]:
        return self._repos.db.fetch_all(
            """
            select p.id, p.agent_id, p.ticker, p.as_of, p.probability, p.direction,
                   p.threshold_pct, p.horizon_days, p.claim_type, p.evidence,
                   p.reasoning_summary, r.outcome, r.actual_value
            from predictions p
            join resolutions r on r.prediction_id = p.id
            where p.experiment_id = %s
              and r.outcome in ('TRUE','FALSE')
              and p.agent_id != %s
              and not exists (select 1 from reflections f where f.prediction_id = p.id)
            order by r.resolved_at
            """,
            (experiment_id, HOUSE_ID),
        )

    async def run_batch(self, experiment_id: str, day: date, broker: DataBroker) -> int:
        rows = self._unreflected(experiment_id)
        candidates = select_notable(
            rows,
            surprise_abs_error=float(self._cfg.get("surprise_abs_error", 0.40)),
            vindication_abs_error=float(self._cfg.get("vindication_abs_error", 0.10)),
            vindication_extreme_p=float(self._cfg.get("vindication_extreme_p", 0.75)),
            cap=int(self._cfg.get("nightly_cap", 10)),
        )
        written = 0
        for cand in candidates:
            row = cand.row
            evidence = row["evidence"] if isinstance(row["evidence"], list) else []
            setup_description = _strip_tickers(
                "; ".join(e.get("description", "") for e in evidence[:4]),
                self._universe,
            )
            payload = json.dumps(
                {
                    "task": "reflect",
                    "prediction": {
                        "id": str(row["id"]),
                        "agent_id": row["agent_id"],
                        "probability": float(row["probability"]),
                        "direction": row["direction"],
                        "threshold_pct": float(row["threshold_pct"]),
                        "horizon_days": row["horizon_days"],
                        "claim_type": row["claim_type"],
                        "reasoning_summary": _strip_tickers(
                            row["reasoning_summary"], self._universe
                        ),
                    },
                    "outcome": row["outcome"],
                    "actual_value": float(row["actual_value"]) if row["actual_value"] else None,
                    "polarity": cand.polarity,
                    "setup_description": setup_description,
                },
                default=str,
            )
            meta = LLMCallMeta(
                agent_id=row["agent_id"],
                stage=Stage.REFLECT,
                ticker=row["ticker"],
                as_of=day,
                experiment_id=experiment_id,
                seed=self._seed,
            )
            try:
                resp = await self._llm.complete(
                    LLMRequest(
                        model=self._model,
                        system=self._prompt,
                        messages=[Message.user_text(payload)],
                        temperature=0.3,
                        max_tokens=1024,
                        meta=meta,
                    )
                )
                body = extract_json(resp.text)
            except Exception as exc:  # noqa: BLE001 — one bad post-mortem must not kill the batch
                log.warning("reflection_failed", prediction_id=str(row["id"]), error=str(exc))
                continue
            body["polarity"] = cand.polarity  # selector's polarity is authoritative
            self._repos.reflections.insert(
                agent_id=row["agent_id"],
                prediction_id=row["id"],
                experiment_id=experiment_id,
                polarity=cand.polarity,
                body=body,
                embedding=self._embedder.embed(embedding_text(body)),
            )
            written += 1
        if written:
            log.info("reflections_written", n=written, experiment=experiment_id, day=str(day))
        return written
