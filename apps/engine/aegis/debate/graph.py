"""Graph assembly: prepare → propose×3 ∥ → gate → rebut×3 ∥ → revise×3 ∥ →
critique → synthesize → persist (FR-DEBATE-1)."""

from __future__ import annotations

from datetime import date
from typing import Any

import structlog
from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, StateGraph

from aegis.core.types import ANALYST_IDS
from aegis.debate.nodes import (
    DebateDeps,
    DebateState,
    critique,
    gate_proposals,
    get_deps,
    make_propose_node,
    make_rebut_node,
    make_revise_node,
    prepare_packet,
    route_after_gate,
    synthesize,
)
from aegis.ledger.models import PredictionRecord
from aegis.ledger.repos import Repos

log = structlog.get_logger()


def make_persist_node(repos: Repos | None):
    async def persist(state: DebateState, config: RunnableConfig) -> dict[str, Any]:
        deps = get_deps(config)
        if repos is None or deps.session_id is None:
            return {}
        as_of = date.fromisoformat(state["as_of"])
        # transcript of record: the full final state minus bulky packet internals
        transcript = {
            "ticker": state["ticker"],
            "as_of": state["as_of"],
            "reference_close": state["reference_close"],
            "packet": state.get("packet"),
            "proposals": state.get("proposals", {}),
            "rebuttals": state.get("rebuttals", {}),
            "revisions": state.get("revisions", {}),
            "critic": state.get("critic", {}),
            "house": state.get("house", {}),
            "errors": state.get("errors", []),
            "status": "complete",
        }
        if deps.event_sink.debate_id is not None:
            debate_id = deps.event_sink.debate_id
            repos.debates.update_state(debate_id, transcript)
        else:
            debate_id = repos.debates.insert(deps.session_id, state["ticker"], transcript)

        prompt_version_ids: dict[str, str] = {}
        for agent_id, prompt in deps.prompts.items():
            prompt_version_ids[agent_id] = repos.prompt_versions.ensure(
                agent_id if agent_id in (*ANALYST_IDS, "critic", "house") else "house",
                prompt.body,
            )

        for agent_id, revision in state.get("revisions", {}).items():
            final = revision["final"]
            repos.predictions.insert(
                PredictionRecord(
                    debate_id=debate_id,
                    session_id=deps.session_id,
                    experiment_id=deps.experiment_id,
                    agent_id=agent_id,
                    prompt_version=prompt_version_ids[agent_id],
                    ticker=state["ticker"],
                    claim_type=final["claim_type"],
                    direction=final["direction"],
                    threshold_pct=final["threshold_pct"],
                    horizon_days=final["horizon_days"],
                    probability=final["probability"],
                    p_initial=revision.get("p_initial"),
                    reference_close=state["reference_close"],
                    as_of=as_of,
                    resolve_on=deps.calendar.add_trading_days(as_of, final["horizon_days"]),
                    evidence=final["evidence"],
                    reasoning_summary=final["reasoning_summary"],
                    reflections_used=state["proposals"][agent_id].get("reflections_used", []),
                    fabrication_flag=revision.get("fabrication_flag", False),
                )
            )

        house = state.get("house")
        if house:
            claim = house["claim"]
            house_version = repos.prompt_versions.ensure(
                "house", "deterministic inverse-Brier weighted ensemble (FR-SYNTH-1)"
            )
            repos.predictions.insert(
                PredictionRecord(
                    debate_id=debate_id,
                    session_id=deps.session_id,
                    experiment_id=deps.experiment_id,
                    agent_id="house",
                    prompt_version=house_version,
                    ticker=state["ticker"],
                    claim_type=claim["claim_type"],
                    direction=claim["direction"],
                    threshold_pct=claim["threshold_pct"],
                    horizon_days=claim["horizon_days"],
                    probability=house["probability"],
                    p_initial=None,
                    reference_close=state["reference_close"],
                    as_of=as_of,
                    resolve_on=deps.calendar.add_trading_days(as_of, claim["horizon_days"]),
                    evidence=[
                        {
                            "kind": "memory",
                            "description": "calibration-weighted ensemble of analyst commits",
                            "source_ref": "synthesizer",
                        },
                        {
                            "kind": "memory",
                            "description": f"weights {house['weights']}",
                            "source_ref": "weights_snapshot",
                        },
                    ],
                    reasoning_summary=(house.get("memo") or "house ensemble")[:800],
                    weights_snapshot=house["weights"],
                )
            )

        for agent_id, score in state.get("critic", {}).items():
            repos.critic_scores.insert(
                debate_id,
                agent_id,
                score["critic_model"],
                score["rubric"],
                score["composite"],
            )
        return {"debate_id": str(debate_id)}

    return persist


async def abort_node(state: DebateState, config: RunnableConfig) -> dict[str, Any]:
    log.warning("debate_aborted", ticker=state.get("ticker"))
    return {}


def build_debate_graph(repos: Repos | None):
    graph: StateGraph = StateGraph(DebateState)
    graph.add_node("prepare", prepare_packet)
    for agent_id in ANALYST_IDS:
        graph.add_node(f"propose_{agent_id}", make_propose_node(agent_id))
        graph.add_node(f"rebut_{agent_id}", make_rebut_node(agent_id))
        graph.add_node(f"revise_{agent_id}", make_revise_node(agent_id))
    graph.add_node("gate", gate_proposals)
    graph.add_node("abort", abort_node)
    graph.add_node("critique", critique)
    graph.add_node("synthesize", synthesize)
    graph.add_node("persist", make_persist_node(repos))

    graph.set_entry_point("prepare")
    for agent_id in ANALYST_IDS:
        graph.add_edge("prepare", f"propose_{agent_id}")
        graph.add_edge(f"propose_{agent_id}", "gate")
    graph.add_conditional_edges(
        "gate",
        route_after_gate,
        ["abort", *[f"rebut_{a}" for a in ANALYST_IDS]],
    )
    for agent_id in ANALYST_IDS:
        for peer in ANALYST_IDS:
            graph.add_edge(f"rebut_{agent_id}", f"revise_{peer}")
        graph.add_edge(f"revise_{agent_id}", "critique")
    graph.add_edge("critique", "synthesize")
    graph.add_edge("synthesize", "persist")
    graph.add_edge("persist", END)
    graph.add_edge("abort", END)
    return graph.compile()


async def run_debate(
    ticker: str,
    as_of: date,
    deps: DebateDeps,
    repos: Repos | None,
) -> DebateState:
    graph = build_debate_graph(repos)
    initial: DebateState = {"ticker": ticker, "as_of": as_of.isoformat()}
    config: RunnableConfig = {"configurable": {"deps": deps}}
    return await graph.ainvoke(initial, config)  # type: ignore[return-value]
