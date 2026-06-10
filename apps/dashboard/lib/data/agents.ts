import "server-only";
import { int, num, sql } from "@/lib/db";

export interface ReliabilityBin {
  lo: number;
  hi: number;
  n: number;
  confidence: number | null;
  frequency: number | null;
}

export interface AgentWindowRow {
  window_kind: string;
  as_of: string;
  n: number;
  brier: number | null;
  log_loss: number | null;
  ece: number | null;
  bins: ReliabilityBin[];
  vs_baseline_coin: number | null;
  vs_baseline_baserate: number | null;
  ci_low: number | null;
  ci_high: number | null;
}

function parseBins(v: unknown): ReliabilityBin[] {
  if (!Array.isArray(v)) return [];
  return v.map((b) => {
    const o = (b ?? {}) as Record<string, unknown>;
    const f = (k: string) => {
      if (o[k] === null || o[k] === undefined) return null;
      const n = Number(o[k]);
      return Number.isFinite(n) ? n : null;
    };
    return {
      lo: f("lo") ?? 0,
      hi: f("hi") ?? 0,
      n: f("n") ?? 0,
      confidence: f("confidence"),
      frequency: f("frequency"),
    };
  });
}

function mapWindow(r: Record<string, unknown>): AgentWindowRow {
  return {
    window_kind: String(r.window_kind),
    as_of: String(r.as_of),
    n: int(r.n),
    brier: num(r.brier),
    log_loss: num(r.log_loss),
    ece: num(r.ece),
    bins: parseBins(r.bins),
    vs_baseline_coin: num(r.vs_baseline_coin),
    vs_baseline_baserate: num(r.vs_baseline_baserate),
    ci_low: num(r.ci_low),
    ci_high: num(r.ci_high),
  };
}

/** Latest row for a single window_kind (e.g. 'alltime'). */
export async function getAgentWindow(
  experimentId: string,
  agentId: string,
  windowKind: string
): Promise<AgentWindowRow | null> {
  const rows = await sql()`
    select window_kind, as_of, n, brier, log_loss, ece, bins,
           vs_baseline_coin, vs_baseline_baserate, ci_low, ci_high
    from v_agent_windows
    where experiment_id = ${experimentId}
      and agent_id = ${agentId}
      and window_kind = ${windowKind}
    order by as_of desc
    limit 1
  `;
  const r = rows[0];
  return r ? mapWindow(r) : null;
}

/**
 * Latest row per window_kind matching a prefix ('sector:' / 'horizon:').
 * Flat select + like filter (PostgREST `like` operator equivalent); the
 * "latest per kind" reduction happens in JS.
 */
export async function getAgentWindowsByPrefix(
  experimentId: string,
  agentId: string,
  prefix: string
): Promise<AgentWindowRow[]> {
  const rows = await sql()`
    select window_kind, as_of, n, brier, log_loss, ece, bins,
           vs_baseline_coin, vs_baseline_baserate, ci_low, ci_high
    from v_agent_windows
    where experiment_id = ${experimentId}
      and agent_id = ${agentId}
      and window_kind like ${prefix + "%"}
    order by as_of desc
  `;
  const latest = new Map<string, AgentWindowRow>();
  for (const r of rows) {
    const w = mapWindow(r);
    if (!latest.has(w.window_kind)) latest.set(w.window_kind, w);
  }
  return [...latest.values()].sort((a, b) =>
    a.window_kind.localeCompare(b.window_kind, undefined, { numeric: true })
  );
}

export interface PersuadabilityRow {
  agent_id: string;
  n: number;
  avg_move: number | null;
  moved_count: number;
}

export async function getPersuadability(
  experimentId: string,
  agentId: string
): Promise<PersuadabilityRow | null> {
  const rows = await sql()`
    select agent_id, n, avg_move, moved_count
    from v_persuadability
    where experiment_id = ${experimentId}
      and agent_id = ${agentId}
    limit 1
  `;
  const r = rows[0];
  if (!r) return null;
  return {
    agent_id: String(r.agent_id),
    n: int(r.n),
    avg_move: num(r.avg_move),
    moved_count: int(r.moved_count),
  };
}

export interface AgentCallRow {
  id: string;
  ticker: string;
  as_of: string;
  claim_type: string;
  direction: string;
  threshold_pct: number | null;
  horizon_days: number | null;
  probability: number | null;
  p_initial: number | null;
  debate_id: string;
  outcome: string;
  actual_value: number | null;
  resolved_at: string | null;
  brier_contribution: number | null;
}

export async function getAgentCalls(
  experimentId: string,
  agentId: string,
  order: "best" | "worst",
  limit = 5
): Promise<AgentCallRow[]> {
  const dir = order === "best" ? sql()`asc` : sql()`desc`;
  const rows = await sql()`
    select id, ticker, as_of, claim_type, direction, threshold_pct,
           horizon_days, probability, p_initial, debate_id, outcome,
           actual_value, resolved_at, brier_contribution
    from v_agent_calls
    where experiment_id = ${experimentId}
      and agent_id = ${agentId}
    order by brier_contribution ${dir}
    limit ${limit}
  `;
  return rows.map((r) => ({
    id: String(r.id),
    ticker: String(r.ticker),
    as_of: String(r.as_of),
    claim_type: String(r.claim_type),
    direction: String(r.direction),
    threshold_pct: num(r.threshold_pct),
    horizon_days: num(r.horizon_days),
    probability: num(r.probability),
    p_initial: num(r.p_initial),
    debate_id: String(r.debate_id),
    outcome: String(r.outcome),
    actual_value: num(r.actual_value),
    resolved_at: r.resolved_at ? String(r.resolved_at) : null,
    brier_contribution: num(r.brier_contribution),
  }));
}

export interface PromptVersionRow {
  id: string;
  agent_id: string;
  parent_id: string | null;
  change_note: string | null;
  created_at: string;
}

export async function getPromptVersions(agentId: string): Promise<PromptVersionRow[]> {
  const rows = await sql()`
    select id, agent_id, parent_id, change_note, created_at
    from v_prompt_versions
    where agent_id = ${agentId}
    order by created_at desc
    limit 25
  `;
  return rows.map((r) => ({
    id: String(r.id),
    agent_id: String(r.agent_id),
    parent_id: r.parent_id ? String(r.parent_id) : null,
    change_note: r.change_note ? String(r.change_note) : null,
    created_at: String(r.created_at),
  }));
}

export interface ReflectionRow {
  id: string;
  agent_id: string;
  prediction_id: string;
  polarity: string;
  ticker: string;
  as_of: string;
  created_at: string;
  setup_fingerprint: string;
  diagnosis: string;
  lesson: string;
  what_happened: string;
}

export async function getReflections(
  experimentId: string,
  agentId: string,
  limit = 12
): Promise<ReflectionRow[]> {
  const rows = await sql()`
    select id, agent_id, prediction_id, polarity, body, created_at, ticker, as_of
    from v_reflections_feed
    where experiment_id = ${experimentId}
      and agent_id = ${agentId}
    order by created_at desc
    limit ${limit}
  `;
  return rows.map((r) => {
    const body = (r.body ?? {}) as Record<string, unknown>;
    const s = (k: string) => (typeof body[k] === "string" ? (body[k] as string) : "");
    return {
      id: String(r.id),
      agent_id: String(r.agent_id),
      prediction_id: String(r.prediction_id),
      polarity: String(r.polarity),
      ticker: String(r.ticker),
      as_of: String(r.as_of),
      created_at: String(r.created_at),
      setup_fingerprint: s("setup_fingerprint"),
      diagnosis: s("diagnosis"),
      lesson: s("lesson"),
      what_happened: s("what_happened"),
    };
  });
}
