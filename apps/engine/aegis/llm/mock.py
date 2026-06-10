"""Deterministic mock LLM (provider="mock", the default without an API key).

Design rules:
- Dispatch on LLMCallMeta (agent_id, stage), never on prompt text.
- Plays the SAME tool loop as the real client: emits tool_use blocks, reads the
  tool_result blocks the runner feeds back, and grounds its predictions in real
  broker data. Capability bugs surface even in mock mode because requested
  tools are validated against req.tools.
- All randomness is sha256-seeded from (seed, agent, ticker, as_of, stage), so
  identical runs produce identical output on any machine.
- Per-agent "calibration personalities" (overconfidence/noise) make the
  ensemble-weighting story emerge genuinely: the synthesizer's inverse-Brier
  weights drift away from the overconfident agent because its Brier really is
  worse — nothing is faked downstream of the probability.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from typing import Any

from aegis.core.errors import ToolAccessError
from aegis.core.types import P_MAX, P_MIN, Stage
from aegis.llm.base import (
    LLMRequest,
    LLMResponse,
    TextBlock,
    TokenUsage,
    ToolResultBlock,
    ToolUseBlock,
)

REPAIR_MARKER = "VALIDATION ERRORS"  # runner includes this in repair re-prompts


@dataclass(frozen=True)
class Personality:
    overconfidence: float = 0.0  # pushes p away from 0.5 (miscalibration)
    noise: float = 0.0  # extra random tilt unrelated to data (skill damage)


DEFAULT_PERSONALITIES: dict[str, Personality] = {
    "technical": Personality(overconfidence=0.00, noise=0.02),
    "fundamental": Personality(overconfidence=0.15, noise=0.05),
    "sentiment": Personality(overconfidence=0.35, noise=0.08),
}

_PRIMARY_TOOL = {
    "technical": "get_indicators",
    "fundamental": "get_fundamentals",
    "sentiment": "get_news_sentiment_counts",
}
_SECONDARY_TOOL = {
    "technical": "get_volume_profile",
    "fundamental": "get_peer_comparison",
    "sentiment": "get_company_news",
}


@dataclass
class FaultPlan:
    """Test hook: emit invalid JSON on the first final-output attempt."""

    invalid_json_first_attempt: set[tuple[str, str]] = field(default_factory=set)


def _h(*parts: object) -> int:
    return int.from_bytes(
        hashlib.sha256("|".join(str(p) for p in parts).encode()).digest()[:8], "big"
    )


def _unit(*parts: object) -> float:
    """Deterministic float in [0, 1)."""
    return (_h(*parts) % 1_000_000) / 1_000_000


def _clamp(p: float) -> float:
    return round(min(P_MAX, max(P_MIN, p)), 3)


class MockLLMClient:
    def __init__(
        self,
        personalities: dict[str, Personality] | None = None,
        faults: FaultPlan | None = None,
    ) -> None:
        self._personalities = personalities or DEFAULT_PERSONALITIES
        self._faults = faults or FaultPlan()

    async def complete(self, req: LLMRequest) -> LLMResponse:
        stage = req.meta.stage
        if stage is Stage.PROPOSE:
            content = self._propose_turn(req)
        elif stage is Stage.REBUT:
            content = self._final_json(req, self._rebut(req))
        elif stage is Stage.REVISE:
            content = self._final_json(req, self._revise(req))
        elif stage is Stage.CRITIQUE:
            content = self._final_json(req, self._critique(req))
        elif stage is Stage.ALIGN:
            content = self._final_json(req, self._align(req))
        elif stage is Stage.NARRATIVE:
            content = [TextBlock(text=self._narrative(req))]
        elif stage is Stage.REFLECT:
            content = self._final_json(req, self._reflect(req))
        elif stage is Stage.EVOLVE:
            content = self._final_json(req, self._evolve(req))
        else:  # pragma: no cover
            content = [TextBlock(text="{}")]
        stop = "tool_use" if any(isinstance(b, ToolUseBlock) for b in content) else "end_turn"
        approx_in = sum(len(str(m.content)) for m in req.messages) // 4 + len(req.system) // 4
        approx_out = sum(len(str(b)) for b in content) // 4
        return LLMResponse(
            content=content,
            stop_reason=stop,
            usage=TokenUsage(input_tokens=approx_in, output_tokens=approx_out),
            model="mock",
        )

    # ---------- shared helpers ----------

    def _tool_names(self, req: LLMRequest) -> set[str]:
        return {t.name for t in req.tools}

    def _assistant_turns(self, req: LLMRequest) -> int:
        return sum(1 for m in req.messages if m.role == "assistant")

    def _is_repair(self, req: LLMRequest) -> bool:
        for m in reversed(req.messages):
            if m.role == "user":
                for block in m.content:
                    if isinstance(block, TextBlock) and REPAIR_MARKER in block.text:
                        return True
                break
        return False

    def _user_payload(self, req: LLMRequest) -> dict[str, Any]:
        """First user message is always a single JSON document (runner convention)."""
        for m in req.messages:
            if m.role == "user":
                for block in m.content:
                    if isinstance(block, TextBlock):
                        try:
                            return json.loads(block.text)
                        except json.JSONDecodeError:
                            return {}
        return {}

    def _tool_results(self, req: LLMRequest) -> dict[str, Any]:
        """Map tool name -> parsed result, using our own 'tu_<name>_<n>' ids."""
        results: dict[str, Any] = {}
        for m in req.messages:
            for block in m.content:
                if isinstance(block, ToolResultBlock) and block.tool_use_id.startswith("tu_"):
                    name = "_".join(block.tool_use_id.split("_")[1:-1])
                    try:
                        results[name] = json.loads(block.content)
                    except json.JSONDecodeError:
                        results[name] = block.content
        return results

    def _use_tool(self, req: LLMRequest, name: str, args: dict[str, Any]) -> list[Any]:
        if name not in self._tool_names(req):
            raise ToolAccessError(
                f"mock agent {req.meta.agent_id} scripted to call '{name}' "
                f"but it is not in its registry: {sorted(self._tool_names(req))}"
            )
        turn = self._assistant_turns(req)
        return [ToolUseBlock(id=f"tu_{name}_{turn}", name=name, input=args)]

    def _final_json(self, req: LLMRequest, obj: dict[str, Any]) -> list[Any]:
        key = (req.meta.agent_id, req.meta.stage.value)
        if key in self._faults.invalid_json_first_attempt and not self._is_repair(req):
            return [TextBlock(text='{"probability": "definitely high", "broken":')]
        return [TextBlock(text=json.dumps(obj))]

    # ---------- PROPOSE ----------

    def _propose_turn(self, req: LLMRequest) -> list[Any]:
        agent = req.meta.agent_id
        ticker = req.meta.ticker
        turn = self._assistant_turns(req)
        if self._is_repair(req):
            return self._final_json(req, self._proposal(req))
        if turn == 0:
            return self._use_tool(req, _PRIMARY_TOOL[agent], {"ticker": ticker})
        if turn == 1:
            return self._use_tool(req, _SECONDARY_TOOL[agent], {"ticker": ticker})
        if turn == 2 and "search_reflections" in self._tool_names(req):
            results = self._tool_results(req)
            return self._use_tool(
                req,
                "search_reflections",
                {"query": self._setup_description(agent, results)},
            )
        return self._final_json(req, self._proposal(req))

    def _setup_description(self, agent: str, results: dict[str, Any]) -> str:
        if agent == "technical":
            ind = results.get("get_indicators", {})
            return (
                f"rsi {ind.get('rsi_14', 50):.0f}, 20d vol "
                f"{ind.get('realized_vol_20d_pct', 20):.0f}%, "
                f"{'uptrend' if ind.get('sma_20', 0) > ind.get('sma_50', 0) else 'downtrend'}"
            )
        if agent == "fundamental":
            f = results.get("get_fundamentals", {})
            return f"pe {f.get('pe', 20)}, revenue growth {f.get('revenue_growth_yoy_pct', 5)}%"
        s = results.get("get_news_sentiment_counts", {})
        return (
            f"news volume {s.get('total', 0)}, polarity "
            f"{s.get('positive', 0)}-{s.get('negative', 0)}"
        )

    def _bullish_score(self, agent: str, results: dict[str, Any]) -> float:
        """Data-grounded tilt in [-1, 1]."""
        if agent == "technical":
            ind = results.get("get_indicators", {})
            float(ind.get("rsi_14", 50.0))
            sma20, sma50 = float(ind.get("sma_20", 1.0)), float(ind.get("sma_50", 1.0))
            ret5 = float(ind.get("ret_5d_pct", 0.0))
            pct_b = float(ind.get("bollinger_pct_b", 0.5))
            vol = float(ind.get("realized_vol_20d_pct", 20.0))
            s = (
                0.4 * (1 if sma20 > sma50 else -1)
                + 0.3 * max(-1.0, min(1.0, ret5 / 5.0))
                + 0.3 * (pct_b - 0.5) * 2
            )
            # high vol widens outcomes: shrink conviction (per Graham's own rules)
            return s * max(0.3, 1.0 - vol / 80.0)
        if agent == "fundamental":
            f = results.get("get_fundamentals", {})
            peers = results.get("get_peer_comparison", {})
            growth = float(f.get("revenue_growth_yoy_pct") or 0.0)
            rel_pe = peers.get("pe_vs_peer_median")
            s = max(-0.5, min(0.5, growth / 20.0))
            if rel_pe is not None:
                s += max(-0.5, min(0.5, (1.0 - float(rel_pe))))
            return max(-1.0, min(1.0, s))
        counts = results.get("get_news_sentiment_counts", {})
        total = max(int(counts.get("total", 0)), 1)
        polarity = (int(counts.get("positive", 0)) - int(counts.get("negative", 0))) / total
        primary_boost = min(int(counts.get("primary_source_count", 0)) / 3.0, 1.0)
        return max(
            -1.0, min(1.0, 0.8 * polarity + 0.2 * primary_boost * (1 if polarity >= 0 else -1))
        )

    def _proposal(self, req: LLMRequest) -> dict[str, Any]:
        agent, ticker = req.meta.agent_id, req.meta.ticker
        as_of = req.meta.as_of
        results = self._tool_results(req)
        persona = self._personalities.get(agent, Personality())
        s = self._bullish_score(agent, results)
        noise = (_unit(req.meta.seed, agent, ticker, as_of, "noise") - 0.5) * 2 * persona.noise
        jitter = (_unit(req.meta.seed, agent, ticker, as_of, "jitter") - 0.5) * 0.08
        p_up = 0.5 + 0.30 * s + noise + jitter
        p_up = 0.5 + (p_up - 0.5) * (1 + persona.overconfidence)  # miscalibration
        direction = "above" if p_up >= 0.5 else "below"
        h = _h(req.meta.seed, agent, ticker, as_of, "claim")
        threshold = [1.0, 1.5, 2.0, 2.0, 2.0][h % 5]
        horizon = [5, 5, 5, 10, 3][(h // 5) % 5]
        claim_type = "TOUCH_WITHIN_HORIZON" if h % 7 == 0 else "CLOSE_VS_REFERENCE"
        signed_threshold = threshold if direction == "above" else -threshold
        p_claim = p_up if direction == "above" else 1 - p_up
        p_claim = _clamp(p_claim - threshold * 0.04)  # further targets are harder

        evidence = self._evidence(agent, results)
        reflections = results.get("search_reflections", [])
        reflection_note = None
        if isinstance(reflections, list) and reflections:
            top = reflections[0]
            evidence.append(
                {
                    "kind": "memory",
                    "description": f"past lesson: {str(top.get('lesson', ''))[:120]}".strip(),
                    "source_ref": str(top.get("id", "reflection")),
                }
            )
            shift = -0.02 if top.get("polarity") == "mistake" else 0.01
            p_claim = _clamp(p_claim + shift)
            reflection_note = (
                f"Retrieved {len(reflections)} reflection(s); the closest match "
                f"({top.get('polarity', '?')}) moved my estimate by {shift:+.2f}. "
                "Single-case lessons are weak evidence, weighted accordingly."
            )
        summary, thesis = self._narrative_for(agent, ticker, results, direction, p_claim)
        return {
            "draft": {
                "ticker": ticker,
                "claim_type": claim_type,
                "direction": direction,
                "threshold_pct": signed_threshold,
                "horizon_days": horizon,
                "probability": p_claim,
                "evidence": evidence[:6],
                "reasoning_summary": summary,
            },
            "thesis": thesis,
            "reflection_note": reflection_note,
        }

    def _evidence(self, agent: str, results: dict[str, Any]) -> list[dict[str, Any]]:
        if agent == "technical":
            ind = results.get("get_indicators", {})
            vol = results.get("get_volume_profile", {})
            return [
                {
                    "kind": "technical",
                    "description": f"RSI-14 at {ind.get('rsi_14', 50)}",
                    "source_ref": "rsi_14",
                },
                {
                    "kind": "technical",
                    "description": (
                        f"SMA-20 {ind.get('sma_20', 0)} vs SMA-50 {ind.get('sma_50', 0)}"
                    ),
                    "source_ref": "sma_20",
                },
                {
                    "kind": "technical",
                    "description": (
                        f"20d realized vol {ind.get('realized_vol_20d_pct', 0)}% with "
                        f"volume z-score {vol.get('volume_zscore_20d', 0)}"
                    ),
                    "source_ref": "realized_vol_20d_pct",
                },
            ]
        if agent == "fundamental":
            f = results.get("get_fundamentals", {})
            peers = results.get("get_peer_comparison", {})
            return [
                {
                    "kind": "fundamental",
                    "description": (
                        f"P/E {f.get('pe', 'n/a')} vs peer median {peers.get('peer_median_pe', 'n/a')}"
                    ),
                    "source_ref": "pe",
                },
                {
                    "kind": "fundamental",
                    "description": f"Revenue growth {f.get('revenue_growth_yoy_pct', 'n/a')}% YoY",
                    "source_ref": "revenue_growth_yoy_pct",
                },
            ]
        counts = results.get("get_news_sentiment_counts", {})
        news = results.get("get_company_news", [])
        first_headline = news[0]["headline"] if isinstance(news, list) and news else "no headlines"
        return [
            {
                "kind": "news",
                "description": (
                    f"{counts.get('total', 0)} headlines in 7d: {counts.get('positive', 0)} "
                    f"positive vs {counts.get('negative', 0)} negative"
                ),
                "source_ref": "news_sentiment_counts",
            },
            {
                "kind": "news",
                "description": f"Most recent: {first_headline[:80]}",
                "source_ref": news[0]["url"] if isinstance(news, list) and news else "news_feed",
            },
        ]

    def _narrative_for(
        self,
        agent: str,
        ticker: str,
        results: dict[str, Any],
        direction: str,
        p: float,
    ) -> tuple[str, str]:
        stance = "favors upside" if direction == "above" else "favors downside"
        if agent == "technical":
            ind = results.get("get_indicators", {})
            core = (
                f"RSI-14 at {ind.get('rsi_14', 50)} with SMA-20 at {ind.get('sma_20', 0)} "
                f"against SMA-50 at {ind.get('sma_50', 0)}; 20d realized vol "
                f"{ind.get('realized_vol_20d_pct', 0)}%"
            )
        elif agent == "fundamental":
            f = results.get("get_fundamentals", {})
            core = (
                f"P/E {f.get('pe', 'n/a')} with revenue growth "
                f"{f.get('revenue_growth_yoy_pct', 'n/a')}% YoY"
            )
        else:
            c = results.get("get_news_sentiment_counts", {})
            core = (
                f"{c.get('total', 0)} headlines with polarity {c.get('positive', 0)}-"
                f"{c.get('negative', 0)} and {c.get('primary_source_count', 0)} primary sources"
            )
        summary = f"{core}; the balance of evidence {stance} at p={p}."
        thesis = (
            f"For {ticker}: {core}. Read through my lens this {stance} over the horizon. "
            f"Confidence is tempered by signal disagreement and regime uncertainty."
        )
        return summary, thesis

    # ---------- REBUT ----------

    def _rebut(self, req: LLMRequest) -> dict[str, Any]:
        payload = self._user_payload(req)
        rebuttals = []
        for peer in payload.get("peers", []):
            evidence = peer.get("draft", {}).get("evidence", [])
            if not evidence:
                continue
            idx = _h(req.meta.seed, req.meta.agent_id, peer.get("agent_id"), req.meta.ticker) % len(
                evidence
            )
            target = evidence[idx]
            severity = (
                1
                + _h(
                    req.meta.seed,
                    "sev",
                    req.meta.agent_id,
                    peer.get("agent_id"),
                    req.meta.ticker,
                    req.meta.as_of,
                )
                % 5
            )
            rebuttals.append(
                {
                    "target_agent": peer.get("agent_id", "unknown"),
                    "target_evidence_ref": target.get("source_ref", "unknown"),
                    "attack": (
                        f"The item '{target.get('description', '')[:60]}' is your weakest link: "
                        "it is a single-source signal extrapolated beyond its horizon, and you "
                        "have not shown it binds within the claim window."
                    ),
                    "severity": severity,
                }
            )
        return {"rebuttals": rebuttals}

    # ---------- REVISE ----------

    def _revise(self, req: LLMRequest) -> dict[str, Any]:
        payload = self._user_payload(req)
        proposal = payload.get("proposal", {})
        draft = dict(proposal.get("draft", {}))
        attacks = payload.get("attacks", [])
        responses = []
        accepted = 0
        for attack in attacks:
            accept = int(attack.get("severity", 1)) >= 4
            accepted += int(accept)
            responses.append(
                {
                    "target_agent": attack.get("from_agent", attack.get("target_agent", "peer")),
                    "accepted": accept,
                    "justification": (
                        "Accepted: the attack identifies real fragility in that evidence item."
                        if accept
                        else "Rejected: the attack mischaracterizes the evidence; the signal binds within the horizon."
                    ),
                }
            )
        p_old = float(draft.get("probability", 0.5))
        p_new = _clamp(p_old + (0.5 - p_old) * 0.12 * accepted)
        draft["probability"] = p_new
        note = (
            f"Accepted {accepted}/{len(attacks)} attacks; probability moved {p_old:.3f} → {p_new:.3f}."
            if accepted
            else "No attack carried new information; probability unchanged and defended."
        )
        return {"final": draft, "responses": responses, "revision_note": note}

    # ---------- CRITIQUE ----------

    def _critique(self, req: LLMRequest) -> dict[str, Any]:
        payload = self._user_payload(req)
        transcript = payload.get("transcript", {})
        scores: dict[str, Any] = {}
        for agent_id, record in transcript.items():
            h = _h(req.meta.seed, "critic", agent_id, req.meta.ticker, req.meta.as_of)
            fabricated = bool(record.get("fabrication_flag", False))
            n_evidence = len(record.get("proposal", {}).get("draft", {}).get("evidence", []))
            rebuttals = record.get("rebuttals_authored", [])
            avg_sev = (
                sum(r.get("severity", 1) for r in rebuttals) / len(rebuttals) if rebuttals else 0
            )
            accepted_any = any(
                r.get("accepted") for r in record.get("revision", {}).get("responses", [])
            )
            p_moved = bool(record.get("p_moved", False))

            grounding = 2 if fabricated else min(5, 3 + n_evidence // 2 + h % 2)
            coherence = 3 + (h >> 2) % 3
            rebuttal_q = min(5, max(1, round(avg_sev)))
            honesty = 4 if accepted_any else (3 if p_moved else 2 + (h >> 4) % 2)
            calibration = 3 + (h >> 6) % 3

            def item(score: int, text: str) -> dict[str, Any]:
                return {"score": score, "justification": text}

            scores[agent_id] = {
                "evidence_grounding": item(
                    grounding,
                    "A cited number lacks a tool-result trace."
                    if fabricated
                    else f"All {n_evidence} evidence items trace to cited tool outputs.",
                ),
                "logical_coherence": item(
                    coherence,
                    "Conclusion follows from the stated evidence chain without contradiction.",
                ),
                "rebuttal_quality": item(
                    rebuttal_q,
                    f"Average attack severity {avg_sev:.1f}; targets specific evidence refs rather than restating its own thesis.",
                ),
                "intellectual_honesty": item(
                    honesty,
                    "Accepted the valid attack and updated."
                    if accepted_any
                    else "Defended its probability without engaging the strongest counterargument.",
                ),
                "calibration_discipline": item(
                    calibration, "Stated probability is roughly proportionate to evidence strength."
                ),
            }
        return {"scores": scores}

    # ---------- ALIGN ----------

    def _align(self, req: LLMRequest) -> dict[str, Any]:
        payload = self._user_payload(req)
        own = payload.get("own_draft", {})
        claim = payload.get("claim", {})
        p = float(own.get("probability", 0.5))
        same_direction = own.get("direction") == claim.get("direction")
        p_aligned = p if same_direction else 1 - p
        own_thr = abs(float(own.get("threshold_pct", 2.0)))
        claim_thr = abs(float(claim.get("threshold_pct", 2.0)))
        p_aligned -= (claim_thr - own_thr) * 0.03  # further target -> slightly less likely
        return {"probability": _clamp(p_aligned)}

    # ---------- NARRATIVE ----------

    def _narrative(self, req: LLMRequest) -> str:
        payload = self._user_payload(req)
        claim = payload.get("claim", {})
        weights = payload.get("weights", {})
        p = payload.get("probability", 0.5)
        wtxt = ", ".join(f"{k} {v:.2f}" for k, v in weights.items())
        return (
            f"House view on {req.meta.ticker}: p={p} that the close finishes "
            f"{claim.get('direction', '?')} {claim.get('threshold_pct', '?')}% of reference within "
            f"{claim.get('horizon_days', '?')} trading days. Analysts disagreed on signal "
            f"strength; cross-examination moved the marginal probabilities. "
            f"Calibration weights: {wtxt}. This memo is presentation-only."
        )

    # ---------- REFLECT ----------

    def _reflect(self, req: LLMRequest) -> dict[str, Any]:
        payload = self._user_payload(req)
        pred = payload.get("prediction", {})
        outcome = payload.get("outcome", "FALSE")
        polarity = payload.get("polarity", "mistake")
        setup = payload.get("setup_description", "directional setup, mixed signals")
        agent = pred.get("agent_id", req.meta.agent_id)
        p = pred.get("probability", 0.5)
        direction = pred.get("direction", "above")
        if polarity == "mistake":
            diagnosis = (
                f"over-weighted the primary signal; p={p} was disproportionate to evidence breadth"
            )
            lesson = (
                "when the primary signal is single-source and realized vol is elevated, "
                "cap directional confidence at 0.65"
            )
        else:
            diagnosis = f"signal confluence was real; p={p} was proportionate"
            lesson = (
                "when independent signals agree and vol is moderate, confidence near "
                f"{p} is justified for {direction} claims"
            )
        return {
            "agent_id": agent,
            "prediction_id": pred.get("id", ""),
            "setup_fingerprint": setup,
            "what_was_believed": (
                f"claimed {direction} {pred.get('threshold_pct', '?')}% within "
                f"{pred.get('horizon_days', '?')}td at p={p}"
            ),
            "what_happened": f"resolved {outcome}",
            "diagnosis": diagnosis,
            "lesson": lesson,
            "polarity": polarity,
        }

    # ---------- EVOLVE ----------

    def _evolve(self, req: LLMRequest) -> dict[str, Any]:
        payload = self._user_payload(req)
        lessons = payload.get("lessons", [])
        amendments = []
        for lesson in lessons[:5]:
            amendments.append(
                {
                    "rule": str(lesson)[:200],
                    "rationale": "Recurs across multiple resolved mistakes in the reflection corpus.",
                }
            )
        if not amendments:
            amendments = [
                {
                    "rule": "In high-volatility regimes, cap directional confidence at 0.65.",
                    "rationale": "Most frequent mistake pattern in the corpus.",
                }
            ]
        return {"amendments": amendments}
