import "server-only";
import { int, sql } from "@/lib/db";
import type { DebateEvent } from "@/lib/transcript";

/** Incremental read for the live viewer poller (seq > since). */
export async function getDebateEvents(
  debateId: string,
  sinceSeq: number,
  limit = 500
): Promise<DebateEvent[]> {
  const rows = await sql()`
    select id, debate_id, seq, stage, agent_id, payload, created_at
    from v_debate_events
    where debate_id = ${debateId}
      and seq > ${sinceSeq}
    order by seq asc
    limit ${limit}
  `;
  return rows.map((r) => ({
    id: int(r.id),
    debate_id: String(r.debate_id),
    seq: int(r.seq),
    stage: String(r.stage),
    agent_id: r.agent_id ? String(r.agent_id) : null,
    payload: r.payload,
    created_at: String(r.created_at),
  }));
}
