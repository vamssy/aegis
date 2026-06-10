import "server-only";
import { sql } from "@/lib/db";

export interface ExperimentRow {
  id: string;
  kind: string;
  created_at: string;
}

/** SELECT id, kind FROM v_experiments — PostgREST-equivalent flat read. */
export async function listExperiments(): Promise<ExperimentRow[]> {
  const rows = await sql()`
    select id, kind, created_at
    from v_experiments
    order by created_at asc
  `;
  return rows.map((r) => ({
    id: String(r.id),
    kind: String(r.kind),
    created_at: String(r.created_at),
  }));
}

/** Layout-safe variant: returns [] when the DB is unreachable (e.g. build). */
export async function listExperimentsSafe(): Promise<ExperimentRow[]> {
  try {
    return await listExperiments();
  } catch {
    return [];
  }
}
