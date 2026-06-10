import "server-only";
import { int, num, sql } from "@/lib/db";

export interface ShortlistEntry {
  ticker: string;
  composite_z: number | null;
  volume_z: number | null;
  news_volume_z: number | null;
  abs_return_1d_z: number | null;
  extreme_52w_z: number | null;
}

export interface SessionRow {
  id: string;
  experiment_id: string;
  as_of: string;
  status: string;
  shortlist: ShortlistEntry[];
  cost_usd: number | null;
  started_at: string | null;
  finished_at: string | null;
  debate_count: number;
  prediction_count: number;
}

function parseShortlist(v: unknown): ShortlistEntry[] {
  if (!Array.isArray(v)) return [];
  return v.map((e) => {
    const o = (e ?? {}) as Record<string, unknown>;
    const f = (k: string) => {
      const n = Number(o[k]);
      return Number.isFinite(n) ? n : null;
    };
    return {
      ticker: String(o.ticker ?? ""),
      composite_z: f("composite_z"),
      volume_z: f("volume_z"),
      news_volume_z: f("news_volume_z"),
      abs_return_1d_z: f("abs_return_1d_z"),
      extreme_52w_z: f("extreme_52w_z"),
    };
  });
}

function mapSession(r: Record<string, unknown>): SessionRow {
  return {
    id: String(r.id),
    experiment_id: String(r.experiment_id),
    as_of: String(r.as_of),
    status: String(r.status),
    shortlist: parseShortlist(r.shortlist),
    cost_usd: num(r.cost_usd),
    started_at: r.started_at ? String(r.started_at) : null,
    finished_at: r.finished_at ? String(r.finished_at) : null,
    debate_count: int(r.debate_count),
    prediction_count: int(r.prediction_count),
  };
}

export async function listSessions(
  experimentId: string,
  limit = 60
): Promise<SessionRow[]> {
  const rows = await sql()`
    select id, experiment_id, as_of, status, shortlist, cost_usd,
           started_at, finished_at, debate_count, prediction_count
    from v_sessions
    where experiment_id = ${experimentId}
    order by as_of desc
    limit ${limit}
  `;
  return rows.map(mapSession);
}

export async function getSession(id: string): Promise<SessionRow | null> {
  const rows = await sql()`
    select id, experiment_id, as_of, status, shortlist, cost_usd,
           started_at, finished_at, debate_count, prediction_count
    from v_sessions
    where id = ${id}
    limit 1
  `;
  const r = rows[0];
  return r ? mapSession(r) : null;
}

export async function listRunningSessions(experimentId: string): Promise<SessionRow[]> {
  const rows = await sql()`
    select id, experiment_id, as_of, status, shortlist, cost_usd,
           started_at, finished_at, debate_count, prediction_count
    from v_sessions
    where experiment_id = ${experimentId}
      and status = 'running'
    order by as_of desc
  `;
  return rows.map(mapSession);
}

export async function getLatestSession(experimentId: string): Promise<SessionRow | null> {
  const rows = await sql()`
    select id, experiment_id, as_of, status, shortlist, cost_usd,
           started_at, finished_at, debate_count, prediction_count
    from v_sessions
    where experiment_id = ${experimentId}
      and status = 'complete'
    order by as_of desc
    limit 1
  `;
  const r = rows[0];
  return r ? mapSession(r) : null;
}

export interface SessionDebateRow {
  id: string;
  session_id: string;
  experiment_id: string;
  as_of: string;
  ticker: string;
  prediction_count: number;
  true_count: number;
  false_count: number;
  house_probability: number | null;
}

export async function listSessionDebates(sessionId: string): Promise<SessionDebateRow[]> {
  const rows = await sql()`
    select id, session_id, experiment_id, as_of, ticker,
           prediction_count, true_count, false_count, house_probability
    from v_session_debates
    where session_id = ${sessionId}
    order by ticker asc
  `;
  return rows.map((r) => ({
    id: String(r.id),
    session_id: String(r.session_id),
    experiment_id: String(r.experiment_id),
    as_of: String(r.as_of),
    ticker: String(r.ticker),
    prediction_count: int(r.prediction_count),
    true_count: int(r.true_count),
    false_count: int(r.false_count),
    house_probability: num(r.house_probability),
  }));
}
