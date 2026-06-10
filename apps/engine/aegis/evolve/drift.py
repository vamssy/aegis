"""Critic drift audit (FR-CRITIC-5): re-score random past debates with the
current Critic and compare composites; deltas beyond a threshold flag review."""

from __future__ import annotations

import json
from datetime import date
from typing import Any

import numpy as np

from aegis.agents.prompts import PromptVersion
from aegis.agents.runner import run_agent_stage
from aegis.core.types import Stage
from aegis.debate.schemas import CriticOutput
from aegis.ledger.repos import Repos
from aegis.llm.base import LLMCallMeta, LLMClient

DRIFT_THRESHOLD = 0.75  # mean |composite delta| beyond this -> review flag


async def critic_drift_audit(
    repos: Repos,
    llm: LLMClient,
    critic_prompt: PromptVersion,
    critic_model: str,
    experiment_id: str,
    sample_size: int = 10,
    seed: int = 42,
) -> dict[str, Any]:
    rows = repos.db.fetch_all(
        """
        select d.id, d.ticker, d.state, s.as_of
        from debates d
        join sessions s on s.id = d.session_id
        where s.experiment_id = %s and d.state ? 'critic'
        """,
        (experiment_id,),
    )
    if not rows:
        return {"audited": 0, "flagged": False, "reason": "no scored debates"}
    rng = np.random.default_rng(seed)
    sample = list(rng.choice(len(rows), size=min(sample_size, len(rows)), replace=False))
    deltas: list[float] = []
    for i in sample:
        row = rows[int(i)]
        state = row["state"]
        transcript: dict[str, Any] = {}
        for agent_id, revision in (state.get("revisions") or {}).items():
            proposal = state["proposals"][agent_id]
            transcript[agent_id] = {
                "proposal": proposal["proposal"],
                "fabrication_flag": revision.get("fabrication_flag", False),
                "rebuttals_authored": state.get("rebuttals", {}).get(agent_id, []),
                "attacks_received": [],
                "revision": {
                    "responses": revision["responses"],
                    "revision_note": revision["revision_note"],
                },
                "p_moved": revision.get("p_initial") != revision.get("p_final"),
            }
        if not transcript:
            continue
        meta = LLMCallMeta(
            agent_id="critic",
            stage=Stage.CRITIQUE,
            ticker=row["ticker"],
            as_of=row["as_of"] if isinstance(row["as_of"], date) else None,
            experiment_id=experiment_id,
            seed=seed,
        )
        result = await run_agent_stage(
            llm,
            meta,
            model=critic_model,
            system_prompt=critic_prompt.body,
            user_payload=json.dumps({"task": "critique", "ticker": row["ticker"],
                                     "transcript": transcript}),
            output_model=CriticOutput,
            max_tokens=4096,
        )
        if result.output is None:
            continue
        original = state.get("critic", {})
        for agent_id, rubric in result.output.scores.items():
            if agent_id in original:
                deltas.append(
                    abs(rubric.composite() - float(original[agent_id]["composite"]))
                )
    mean_delta = float(np.mean(deltas)) if deltas else 0.0
    return {
        "audited": len(sample),
        "comparisons": len(deltas),
        "mean_abs_delta": round(mean_delta, 4),
        "max_abs_delta": round(float(np.max(deltas)), 4) if deltas else 0.0,
        "threshold": DRIFT_THRESHOLD,
        "flagged": mean_delta > DRIFT_THRESHOLD,
    }
