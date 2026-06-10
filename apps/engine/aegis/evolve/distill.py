"""Prompt evolution step 1 (FR-IMPROVE-3): distill mistake-polarity reflections
into <= 5 candidate instruction amendments. A human approves; nothing
auto-deploys without the A/B report — that is the safety story for
self-modification."""

from __future__ import annotations

from dataclasses import dataclass
import json

from aegis.agents.prompts import PromptVersion
from aegis.agents.runner import extract_json
from aegis.core.types import Stage
from aegis.ledger.repos import Repos
from aegis.llm.base import LLMCallMeta, LLMClient, LLMRequest, Message

DISTILL_SYSTEM_PROMPT = """You distill an analyst agent's accumulated post-mortem lessons into
at most 5 candidate operating-rule amendments for its system prompt. Each rule
must be a conditional ("when X, do Y"), grounded in recurring patterns across
the lessons — not one-off anecdotes. Output JSON {"amendments": [{"rule", "rationale"}]}."""


@dataclass
class DistillResult:
    agent_id: str
    amendments: list[dict[str, str]]
    n_reflections_used: int
    candidate_body: str
    candidate_version_id: str


def build_candidate_prompt(current_body: str, amendments: list[dict[str, str]], revision: int) -> str:
    rules = "\n".join(f"- {a['rule']}" for a in amendments)
    return (
        f"{current_body.rstrip()}\n\n"
        f"Learned operating rules (distilled from your resolved post-mortems, r{revision}):\n"
        f"{rules}\n"
    )


async def distill(
    repos: Repos,
    llm: LLMClient,
    agent_id: str,
    experiment_id: str,
    current_prompt: PromptVersion,
    distill_model: str,
    seed: int = 42,
) -> DistillResult:
    reflections = repos.reflections.for_agent(agent_id, experiment_id, polarity="mistake")
    lessons = [
        (r["body"] or {}).get("lesson", "")
        for r in reflections
        if (r["body"] or {}).get("lesson")
    ]
    payload = json.dumps({"task": "evolve", "agent_id": agent_id, "lessons": lessons})
    resp = await llm.complete(
        LLMRequest(
            model=distill_model,
            system=DISTILL_SYSTEM_PROMPT,
            messages=[Message.user_text(payload)],
            temperature=0.3,
            max_tokens=2048,
            meta=LLMCallMeta(
                agent_id=agent_id, stage=Stage.EVOLVE, experiment_id=experiment_id, seed=seed
            ),
        )
    )
    data = extract_json(resp.text)
    amendments = list(data.get("amendments", []))[:5]
    revision = len(repos.prompt_versions.history(agent_id)) + 1
    candidate_body = build_candidate_prompt(current_prompt.body, amendments, revision)
    from aegis.agents.prompts import version_id_for

    return DistillResult(
        agent_id=agent_id,
        amendments=amendments,
        n_reflections_used=len(lessons),
        candidate_body=candidate_body,
        candidate_version_id=version_id_for(candidate_body),
    )
