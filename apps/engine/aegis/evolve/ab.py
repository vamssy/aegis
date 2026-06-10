"""Prompt evolution step 2 (FR-IMPROVE-3): A/B replay over a held-out window —
control (current prompt) vs treatment (candidate). Brier delta + bootstrap CI
stored in evolution_reports; verdict stays 'pending' until a human deploys."""

from __future__ import annotations

from dataclasses import dataclass
from dataclasses import replace as dc_replace
from datetime import date
from typing import Any

import numpy as np

from aegis.agents.prompts import PromptVersion, version_id_for
from aegis.ledger.repos import Repos
from aegis.replay.loop import ReplayConfig, run_replay
from aegis.scoring.brier import PO, brier, mean_brier


@dataclass
class ABReport:
    agent_id: str
    old_version: str
    new_version: str
    control_experiment: str
    treatment_experiment: str
    n_control: int
    n_treatment: int
    brier_control: float | None
    brier_treatment: float | None
    brier_delta: float | None  # control − treatment; positive = improvement
    ci_low: float | None
    ci_high: float | None


def _delta_ci(
    control: list[float], treatment: list[float], resamples: int = 1000, alpha: float = 0.10
) -> tuple[float, float]:
    rng = np.random.default_rng(42)
    c, t = np.asarray(control), np.asarray(treatment)
    deltas = np.empty(resamples)
    for i in range(resamples):
        deltas[i] = float(
            np.mean(rng.choice(c, len(c), replace=True))
            - np.mean(rng.choice(t, len(t), replace=True))
        )
    return float(np.quantile(deltas, alpha / 2)), float(np.quantile(deltas, 1 - alpha / 2))


async def run_ab_comparison(
    agent_id: str,
    candidate_body: str,
    tag: str,
    window: tuple[date, date],
    base_replay_cfg: ReplayConfig,
    prompts: dict[str, PromptVersion],
    repos: Repos,
    replay_kwargs: dict[str, Any],
) -> ABReport:
    """Runs two replays differing only in the agent's system prompt."""
    control_id = f"ab-{tag}-control"
    treatment_id = f"ab-{tag}-treatment"
    old_prompt = prompts[agent_id]
    new_prompt = PromptVersion(
        agent_id=agent_id,
        body=candidate_body,
        version_id=version_id_for(candidate_body),
        filename="candidate",
    )
    for experiment_id, prompt_set in [
        (control_id, prompts),
        (treatment_id, {**prompts, agent_id: new_prompt}),
    ]:
        cfg = dc_replace(
            base_replay_cfg,
            experiment_id=experiment_id,
            start=window[0],
            end=window[1],
        )
        await run_replay(cfg, repos=repos, prompts=prompt_set, **replay_kwargs)

    control_pairs = [
        PO(p.probability, p.o) for p in repos.predictions.resolved_pairs(control_id, agent_id)
    ]
    treatment_pairs = [
        PO(p.probability, p.o) for p in repos.predictions.resolved_pairs(treatment_id, agent_id)
    ]
    report = ABReport(
        agent_id=agent_id,
        old_version=old_prompt.version_id,
        new_version=new_prompt.version_id,
        control_experiment=control_id,
        treatment_experiment=treatment_id,
        n_control=len(control_pairs),
        n_treatment=len(treatment_pairs),
        brier_control=mean_brier(control_pairs) if control_pairs else None,
        brier_treatment=mean_brier(treatment_pairs) if treatment_pairs else None,
        brier_delta=None,
        ci_low=None,
        ci_high=None,
    )
    if control_pairs and treatment_pairs:
        report.brier_delta = report.brier_control - report.brier_treatment  # type: ignore[operator]
        report.ci_low, report.ci_high = _delta_ci(
            [brier(x.p, x.o) for x in control_pairs],
            [brier(x.p, x.o) for x in treatment_pairs],
        )

    # register both versions + the report (verdict pending until human deploys)
    repos.prompt_versions.ensure(agent_id, old_prompt.body)
    repos.prompt_versions.ensure(
        agent_id,
        candidate_body,
        parent_id=old_prompt.version_id,
        change_note=f"evolution candidate ({tag})",
    )
    repos.evolution_reports.insert(
        {
            "agent_id": agent_id,
            "old_version": report.old_version,
            "new_version": report.new_version,
            "control_experiment": control_id,
            "treatment_experiment": treatment_id,
            "brier_delta": round(report.brier_delta, 5) if report.brier_delta is not None else None,
            "ci_low": round(report.ci_low, 5) if report.ci_low is not None else None,
            "ci_high": round(report.ci_high, 5) if report.ci_high is not None else None,
            "n_control": report.n_control,
            "n_treatment": report.n_treatment,
            "verdict": "pending",
            "detail": {"window": [window[0].isoformat(), window[1].isoformat()]},
        }
    )
    return report
