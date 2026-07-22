"""LangGraph nodes for the 4-stage debate protocol (FR-DEBATE-1..6).

State holds JSON-serializable dicts only (it becomes debates.state, the
transcript of record). Mutable dependencies travel via the graph's
`configurable` runtime config (DebateDeps)."""

from __future__ import annotations

import asyncio
import json
import operator
from dataclasses import dataclass, field
from datetime import date
from typing import Annotated, Any, TypedDict
from uuid import UUID

import structlog
from langchain_core.runnables import RunnableConfig

from aegis.agents.fabrication import check_fabrication
from aegis.agents.prompts import PromptVersion
from aegis.agents.runner import run_agent_stage
from aegis.agents.tools import ReflectionSearchFn, ToolContext, ToolRegistry
from aegis.core.calendar import TradingCalendar
from aegis.core.errors import BudgetExceededError
from aegis.core.types import ANALYST_IDS, Stage
from aegis.data.broker import DataBroker
from aegis.debate.alignment import agents_needing_alignment, designate_modal_claim
from aegis.debate.events import EventSink, NullEventSink
from aegis.debate.schemas import (
    AlignmentAnswer,
    CriticOutput,
    PredictionDraft,
    Proposal,
    RebuttalBundle,
    Revision,
)
from aegis.debate.synthesizer import house_probability
from aegis.llm.base import LLMCallMeta, LLMClient, LLMRequest, Message
from aegis.llm.budget import CostTracker

log = structlog.get_logger()

STAGE_TIMEOUT_SECONDS = 90.0
STAGE_RETRIES = 1  # FR-DEBATE-6: one retry per stage

# Explicit output contract — weaker OSS models need the exact allowed values
# spelled out, not just a type name (FR-PRED-1 repair handles the rest).
PROPOSE_CONTRACT = (
    "Use your tools (max 6 calls), check your reflections, then output ONE JSON object "
    "with keys draft, thesis, reflection_note (reflection_note may be null). "
    "The draft object MUST use these EXACT values:\n"
    '  "ticker": the ticker string\n'
    '  "claim_type": exactly "CLOSE_VS_REFERENCE" or "TOUCH_WITHIN_HORIZON"\n'
    '  "direction": exactly "above" or "below"\n'
    '  "threshold_pct": a number like 2.0 (percent move vs reference close)\n'
    '  "horizon_days": exactly one of 3, 5, 10, 21\n'
    '  "probability": a number between 0.05 and 0.95\n'
    '  "evidence": a list of 2-6 objects, each {"kind","description","source_ref"} '
    'where kind is exactly "technical", "fundamental", "news", or "memory"\n'
    '  "reasoning_summary": <=120 words\n'
    "Output only the JSON object, no prose before or after."
)
REVISE_CONTRACT = (
    "Accept or reject each attack with one sentence, then commit your final prediction. "
    "Output ONE JSON object {final, responses, revision_note}. The final object uses the "
    "same EXACT field values as the propose contract "
    '(claim_type "CLOSE_VS_REFERENCE"/"TOUCH_WITHIN_HORIZON", direction "above"/"below", '
    'evidence kind "technical"/"fundamental"/"news"/"memory"). Output only the JSON.'
)
CRITIQUE_CONTRACT = (
    "Score each analyst on the 5 rubric dimensions. Output ONE JSON object with EXACTLY "
    'this shape: {"scores": {"<agent_id>": {"evidence_grounding": {"score": <0-5>, '
    '"justification": "..."}, "logical_coherence": {...}, "rebuttal_quality": {...}, '
    '"intellectual_honesty": {...}, "calibration_discipline": {...}}}}. Use the analyst\'s '
    "agent_id (technical, fundamental, sentiment) as each key. Output only the JSON object."
)


def _merge_dicts(a: dict | None, b: dict | None) -> dict:
    return {**(a or {}), **(b or {})}


class DebateState(TypedDict, total=False):
    ticker: str
    as_of: str  # iso date
    packet: dict[str, Any]
    reference_close: float
    proposals: Annotated[dict[str, Any], _merge_dicts]
    rebuttals: Annotated[dict[str, Any], _merge_dicts]  # keyed by author
    revisions: Annotated[dict[str, Any], _merge_dicts]
    critic: dict[str, Any]
    house: dict[str, Any]
    errors: Annotated[list[dict[str, Any]], operator.add]
    aborted: bool
    debate_id: str


@dataclass
class DebateDeps:
    llm: LLMClient
    broker: DataBroker
    calendar: TradingCalendar
    prompts: dict[str, PromptVersion]  # agent_id -> loaded prompt
    budget_config: dict[str, Any]
    scoring_config: dict[str, Any]
    tracker: CostTracker
    experiment_id: str
    session_id: UUID | None = None
    seed: int = 42
    agent_weights: dict[str, float] = field(default_factory=dict)
    reflection_search: ReflectionSearchFn | None = None
    event_sink: EventSink = field(default_factory=NullEventSink)
    narrative_enabled: bool = True
    blind: Any = None  # BlindContext | None (FR-CONTAM-2)


def get_deps(config: RunnableConfig) -> DebateDeps:
    return config["configurable"]["deps"]  # type: ignore[index,no-any-return]


def _model_for(deps: DebateDeps, stage: str) -> str:
    from aegis.llm.factory import model_for_stage

    return model_for_stage(deps.budget_config, stage)


def _temp_for(deps: DebateDeps, stage: str) -> float:
    from aegis.llm.factory import temperature_for_stage

    return temperature_for_stage(deps.budget_config, stage)


def _meta(deps: DebateDeps, agent_id: str, stage: Stage, state: DebateState) -> LLMCallMeta:
    return LLMCallMeta(
        agent_id=agent_id,
        stage=stage,
        ticker=state["ticker"],
        as_of=date.fromisoformat(state["as_of"]),
        session_id=deps.session_id,
        experiment_id=deps.experiment_id,
        seed=deps.seed,
        debate_key=state["ticker"],
    )


def _payload(deps: DebateDeps, obj: dict[str, Any]) -> str:
    """Stage payloads pass through the blind scrubber when blind mode is on."""
    raw = json.dumps(obj)
    return deps.blind.scrub_json_payload(raw) if deps.blind is not None else raw


def _display_ticker(deps: DebateDeps, ticker: str) -> str:
    if deps.blind is not None:
        return deps.blind.to_pseudo.get(ticker, ticker)
    return ticker


async def _with_stage_guard(coro_factory, stage: str, agent_id: str | None):
    """Timeout + one retry (FR-DEBATE-6). Returns (result, error_dict|None)."""
    last_exc: Exception | None = None
    for _attempt in range(1 + STAGE_RETRIES):
        try:
            return await asyncio.wait_for(coro_factory(), STAGE_TIMEOUT_SECONDS), None
        except TimeoutError as exc:
            last_exc = exc
        except BudgetExceededError:
            raise
        except Exception as exc:
            last_exc = exc
    return None, {"stage": stage, "agent_id": agent_id, "error": str(last_exc)}


# ---------- nodes ----------


async def prepare_packet(state: DebateState, config: RunnableConfig) -> dict[str, Any]:
    deps = get_deps(config)
    packet = deps.broker.get_market_packet(state["ticker"])
    deps.event_sink.emit(
        "prepare",
        None,
        {"ticker": state["ticker"], "reference_close": packet.reference_close},
    )
    return {
        "packet": packet.model_dump(mode="json"),
        "reference_close": packet.reference_close,
        "proposals": {},
        "rebuttals": {},
        "revisions": {},
        "errors": [],
    }


def make_propose_node(agent_id: str):
    async def propose(state: DebateState, config: RunnableConfig) -> dict[str, Any]:
        deps = get_deps(config)
        registry = ToolRegistry(
            ToolContext(
                broker=deps.broker,
                agent_id=agent_id,
                search_reflections=deps.reflection_search,
                blind=deps.blind,
            )
        )
        payload = _payload(
            deps,
            {
                "task": "propose",
                "ticker": _display_ticker(deps, state["ticker"]),
                "as_of": state["as_of"],
                "reference_close": state["reference_close"],
                "instructions": PROPOSE_CONTRACT,
            },
        )

        async def run():
            return await run_agent_stage(
                deps.llm,
                _meta(deps, agent_id, Stage.PROPOSE, state),
                model=_model_for(deps, "propose"),
                system_prompt=deps.prompts[agent_id].body,
                user_payload=payload,
                output_model=Proposal,
                registry=registry,
                tracker=deps.tracker,
                temperature=_temp_for(deps, "propose"),
            )

        result, err = await _with_stage_guard(run, "propose", agent_id)
        if err or result is None or result.output is None:
            error = err or {
                "stage": "propose",
                "agent_id": agent_id,
                "error": result.error if result else "unknown",
            }
            return {"errors": [error]}
        proposal: Proposal = result.output
        draft = proposal.draft
        fabricated, offenders = check_fabrication(
            draft.reasoning_summary,
            result.tool_outputs,
            allowed_extra=[draft.probability, draft.threshold_pct, float(draft.horizon_days)],
        )
        reflections = result.tool_outputs.get("search_reflections") or []
        reflections_used = [r["id"] for r in reflections if isinstance(r, dict) and r.get("id")]
        record = {
            "proposal": proposal.model_dump(mode="json"),
            "fabrication_flag": fabricated,
            "fabrication_offenders": offenders,
            "reflections_used": reflections_used,
            "tool_outputs": result.tool_outputs,
            "repairs_used": result.repairs_used,
        }
        deps.event_sink.emit(
            "propose", agent_id, {"proposal": record["proposal"], "fabrication_flag": fabricated}
        )
        return {"proposals": {agent_id: record}}

    return propose


def gate_proposals(state: DebateState, config: RunnableConfig) -> dict[str, Any]:
    if len(state.get("proposals", {})) < 2:
        log.warning("debate_aborted_insufficient_proposals", ticker=state["ticker"])
        return {"aborted": True}
    return {}


def route_after_gate(state: DebateState) -> str | list[str]:
    if state.get("aborted"):
        return "abort"
    return [f"rebut_{a}" for a in ANALYST_IDS]


def make_rebut_node(agent_id: str):
    async def rebut(state: DebateState, config: RunnableConfig) -> dict[str, Any]:
        deps = get_deps(config)
        if agent_id not in state.get("proposals", {}):
            return {}
        peers = [
            {
                "agent_id": peer,
                "thesis": rec["proposal"]["thesis"],
                "draft": rec["proposal"]["draft"],
            }
            for peer, rec in state["proposals"].items()
            if peer != agent_id
        ]
        if not peers:
            return {}
        payload = _payload(
            deps,
            {
                "task": "rebut",
                "ticker": _display_ticker(deps, state["ticker"]),
                "as_of": state["as_of"],
                "peers": peers,
                "instructions": (
                    "For each peer, attack the SINGLE weakest evidence item "
                    "(<=80 words, severity 1-5). Output JSON {rebuttals: [...]}."
                ),
            },
        )

        async def run():
            return await run_agent_stage(
                deps.llm,
                _meta(deps, agent_id, Stage.REBUT, state),
                model=_model_for(deps, "rebut"),
                system_prompt=deps.prompts[agent_id].body,
                user_payload=payload,
                output_model=RebuttalBundle,
                tracker=deps.tracker,
                temperature=_temp_for(deps, "rebut"),
            )

        result, err = await _with_stage_guard(run, "rebut", agent_id)
        if err or result is None or result.output is None:
            error = err or {
                "stage": "rebut",
                "agent_id": agent_id,
                "error": result.error if result else "unknown",
            }
            return {"errors": [error]}
        bundle = result.output.model_dump(mode="json")
        deps.event_sink.emit("rebut", agent_id, bundle)
        return {"rebuttals": {agent_id: bundle["rebuttals"]}}

    return rebut


def make_revise_node(agent_id: str):
    async def revise(state: DebateState, config: RunnableConfig) -> dict[str, Any]:
        deps = get_deps(config)
        record = state.get("proposals", {}).get(agent_id)
        if record is None:
            return {}
        attacks = []
        for author, rebuttals in state.get("rebuttals", {}).items():
            for r in rebuttals:
                if r["target_agent"] == agent_id:
                    attacks.append({**r, "from_agent": author})
        payload = _payload(
            deps,
            {
                "task": "revise",
                "ticker": _display_ticker(deps, state["ticker"]),
                "as_of": state["as_of"],
                "proposal": record["proposal"],
                "attacks": attacks,
                "instructions": REVISE_CONTRACT,
            },
        )

        async def run():
            return await run_agent_stage(
                deps.llm,
                _meta(deps, agent_id, Stage.REVISE, state),
                model=_model_for(deps, "revise"),
                system_prompt=deps.prompts[agent_id].body,
                user_payload=payload,
                output_model=Revision,
                tracker=deps.tracker,
                temperature=_temp_for(deps, "revise"),
            )

        result, err = await _with_stage_guard(run, "revise", agent_id)
        if err or result is None or result.output is None:
            error = err or {
                "stage": "revise",
                "agent_id": agent_id,
                "error": result.error if result else "unknown",
            }
            return {"errors": [error]}
        revision: Revision = result.output
        p_initial = float(record["proposal"]["draft"]["probability"])
        fabricated, _ = check_fabrication(
            revision.final.reasoning_summary,
            record.get("tool_outputs", {}),
            allowed_extra=[
                revision.final.probability,
                revision.final.threshold_pct,
                float(revision.final.horizon_days),
                p_initial,
            ],
        )
        dump = revision.model_dump(mode="json")
        dump["p_initial"] = p_initial
        dump["p_final"] = revision.final.probability
        dump["fabrication_flag"] = bool(record.get("fabrication_flag")) or fabricated
        deps.event_sink.emit(
            "revise",
            agent_id,
            {
                "revision_note": revision.revision_note,
                "p_initial": p_initial,
                "p_final": revision.final.probability,
            },
        )
        return {"revisions": {agent_id: dump}}

    return revise


async def critique(state: DebateState, config: RunnableConfig) -> dict[str, Any]:
    deps = get_deps(config)
    transcript: dict[str, Any] = {}
    for agent_id in ANALYST_IDS:
        if agent_id not in state.get("revisions", {}):
            continue
        proposal = state["proposals"][agent_id]
        revision = state["revisions"][agent_id]
        transcript[agent_id] = {
            "proposal": proposal["proposal"],
            "fabrication_flag": revision.get("fabrication_flag", False),
            "rebuttals_authored": state.get("rebuttals", {}).get(agent_id, []),
            "attacks_received": [
                {**r, "from_agent": author}
                for author, rebuttals in state.get("rebuttals", {}).items()
                for r in rebuttals
                if r["target_agent"] == agent_id
            ],
            "revision": {
                "responses": revision["responses"],
                "revision_note": revision["revision_note"],
            },
            "p_moved": revision["p_initial"] != revision["p_final"],
        }
    if not transcript:
        return {
            "errors": [{"stage": "critique", "agent_id": None, "error": "no commits to critique"}]
        }
    payload = _payload(
        deps,
        {
            "task": "critique",
            "ticker": _display_ticker(deps, state["ticker"]),
            "transcript": transcript,
            "instructions": CRITIQUE_CONTRACT,
        },
    )

    async def run():
        return await run_agent_stage(
            deps.llm,
            _meta(deps, "critic", Stage.CRITIQUE, state),
            model=_model_for(deps, "critique"),
            system_prompt=deps.prompts["critic"].body,
            user_payload=payload,
            output_model=CriticOutput,
            tracker=deps.tracker,
            temperature=_temp_for(deps, "critique"),
            max_tokens=4096,
        )

    result, err = await _with_stage_guard(run, "critique", "critic")
    if err or result is None or result.output is None:
        error = err or {
            "stage": "critique",
            "agent_id": "critic",
            "error": result.error if result else "unknown",
        }
        return {"errors": [error]}
    weights = deps.scoring_config.get("critic_rubric_weights", {})
    critic_dump: dict[str, Any] = {}
    for agent_id, rubric in result.output.scores.items():
        if agent_id not in transcript:
            continue
        critic_dump[agent_id] = {
            "rubric": rubric.model_dump(mode="json"),
            "composite": round(rubric.composite(weights), 3),
            "critic_model": _model_for(deps, "critique"),
        }
        deps.event_sink.emit("critique", agent_id, critic_dump[agent_id])
    return {"critic": critic_dump}


async def synthesize(state: DebateState, config: RunnableConfig) -> dict[str, Any]:
    deps = get_deps(config)
    drafts: dict[str, PredictionDraft] = {
        agent_id: PredictionDraft.model_validate(rev["final"])
        for agent_id, rev in state.get("revisions", {}).items()
    }
    if not drafts:
        return {
            "errors": [{"stage": "synthesize", "agent_id": None, "error": "no committed drafts"}]
        }
    claim = designate_modal_claim(drafts)
    aligned_probs: dict[str, float] = {
        a: d.probability for a, d in drafts.items() if d.claim == claim
    }
    for agent_id in agents_needing_alignment(drafts, claim):
        payload = _payload(
            deps,
            {
                "task": "align",
                "claim": claim.model_dump(mode="json"),
                "own_draft": drafts[agent_id].model_dump(mode="json"),
                "instructions": "State your probability for the designated claim. JSON {probability}.",
            },
        )

        async def run(payload: str = payload, agent_id: str = agent_id):
            return await run_agent_stage(
                deps.llm,
                _meta(deps, agent_id, Stage.ALIGN, state),
                model=_model_for(deps, "align"),
                system_prompt=deps.prompts[agent_id].body,
                user_payload=payload,
                output_model=AlignmentAnswer,
                tracker=deps.tracker,
                temperature=_temp_for(deps, "align"),
                max_tokens=256,
            )

        result, err = await _with_stage_guard(run, "align", agent_id)
        if err or result is None or result.output is None:
            # fall back: directional flip of its own probability
            own = drafts[agent_id]
            aligned_probs[agent_id] = (
                own.probability
                if own.direction == claim.direction
                else round(1 - own.probability, 3)
            )
        else:
            aligned_probs[agent_id] = result.output.probability

    weights = deps.agent_weights or dict.fromkeys(drafts, 1.0 / len(drafts))
    p_house = house_probability(weights, aligned_probs)

    memo: str | None = None
    if deps.narrative_enabled:
        memo_payload = _payload(
            deps,
            {
                "task": "narrative",
                "claim": claim.model_dump(mode="json"),
                "probability": p_house,
                "weights": weights,
                "aligned_probabilities": aligned_probs,
            },
        )

        async def run_memo():
            deps.tracker.check_and_reserve(_meta(deps, "house", Stage.NARRATIVE, state))
            resp = await deps.llm.complete(
                LLMRequest(
                    model=_model_for(deps, "narrative"),
                    system=deps.prompts["synthesizer_memo"].body,
                    messages=[Message.user_text(memo_payload)],
                    temperature=_temp_for(deps, "narrative"),
                    max_tokens=512,
                    meta=_meta(deps, "house", Stage.NARRATIVE, state),
                )
            )
            deps.tracker.record(resp.model, resp.usage)
            return resp

        memo_result, _memo_err = await _with_stage_guard(run_memo, "narrative", "house")
        if memo_result is not None:
            memo = memo_result.text

    house = {
        "claim": claim.model_dump(mode="json"),
        "probability": p_house,
        "weights": weights,
        "aligned_probabilities": aligned_probs,
        "memo": memo,
    }
    deps.event_sink.emit("synthesize", "house", house)
    return {"house": house}
