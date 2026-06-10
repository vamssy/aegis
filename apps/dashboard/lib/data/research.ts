import "server-only";
import { int, num, sql } from "@/lib/db";

export interface ProcessOutcomePoint {
  debate_id: string;
  agent_id: string;
  critic_composite: number | null;
  brier_contribution: number | null;
  ticker: string;
  as_of: string;
}

export async function getProcessOutcomePoints(
  experimentId: string,
  limit = 2000
): Promise<ProcessOutcomePoint[]> {
  const rows = await sql()`
    select debate_id, agent_id, critic_composite, brier_contribution, ticker, as_of
    from v_process_outcome_points
    where experiment_id = ${experimentId}
    order by as_of asc
    limit ${limit}
  `;
  return rows.map((r) => ({
    debate_id: String(r.debate_id),
    agent_id: String(r.agent_id),
    critic_composite: num(r.critic_composite),
    brier_contribution: num(r.brier_contribution),
    ticker: String(r.ticker),
    as_of: String(r.as_of),
  }));
}

export interface ResearchMetricRow {
  metric: string;
  as_of: string;
  value: unknown;
}

/** Latest row for one metric key. */
export async function getResearchMetric(
  experimentId: string,
  metric: string
): Promise<ResearchMetricRow | null> {
  const rows = await sql()`
    select metric, as_of, value
    from v_research_metrics
    where experiment_id = ${experimentId}
      and metric = ${metric}
    order by as_of desc
    limit 1
  `;
  const r = rows[0];
  if (!r) return null;
  return { metric: String(r.metric), as_of: String(r.as_of), value: r.value };
}

/* Typed projections of the jsonb `value` shapes. */

export interface SpearmanValue {
  rho: number | null;
  ci_low: number | null;
  ci_high: number | null;
  n: number;
  p_value: number | null;
}

export function parseSpearman(value: unknown): SpearmanValue {
  const o = (value ?? {}) as Record<string, unknown>;
  const f = (k: string) => {
    if (o[k] === null || o[k] === undefined) return null;
    const n = Number(o[k]);
    return Number.isFinite(n) ? n : null;
  };
  return {
    rho: f("rho"),
    ci_low: f("ci_low"),
    ci_high: f("ci_high"),
    n: int(o.n),
    p_value: f("p_value"),
  };
}

export interface RewardHackingRow {
  agent_id: string;
  n: number;
  flagged: boolean;
  p_std_first_half: number | null;
  p_std_second_half: number | null;
  resolution_first_half: number | null;
  resolution_second_half: number | null;
}

export function parseRewardHacking(value: unknown): RewardHackingRow[] {
  const o = (value ?? {}) as Record<string, unknown>;
  return Object.entries(o).map(([agent_id, v]) => {
    const e = (v ?? {}) as Record<string, unknown>;
    const f = (k: string) => {
      if (e[k] === null || e[k] === undefined) return null;
      const n = Number(e[k]);
      return Number.isFinite(n) ? n : null;
    };
    return {
      agent_id,
      n: int(e.n),
      flagged: e.flagged === true,
      p_std_first_half: f("p_std_first_half"),
      p_std_second_half: f("p_std_second_half"),
      resolution_first_half: f("resolution_first_half"),
      resolution_second_half: f("resolution_second_half"),
    };
  });
}

export interface CriticDriftValue {
  audited: number;
  comparisons: number;
  flagged: boolean;
  threshold: number | null;
  mean_abs_delta: number | null;
  max_abs_delta: number | null;
}

export function parseCriticDrift(value: unknown): CriticDriftValue {
  const o = (value ?? {}) as Record<string, unknown>;
  const f = (k: string) => {
    if (o[k] === null || o[k] === undefined) return null;
    const n = Number(o[k]);
    return Number.isFinite(n) ? n : null;
  };
  return {
    audited: int(o.audited),
    comparisons: int(o.comparisons),
    flagged: o.flagged === true,
    threshold: f("threshold"),
    mean_abs_delta: f("mean_abs_delta"),
    max_abs_delta: f("max_abs_delta"),
  };
}
