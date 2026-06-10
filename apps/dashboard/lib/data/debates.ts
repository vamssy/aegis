import "server-only";
import { sql } from "@/lib/db";
import { parseTranscript, type Transcript } from "@/lib/transcript";

export interface DebateTranscriptRow {
  id: string;
  session_id: string;
  experiment_id: string;
  as_of: string;
  ticker: string;
  transcript: Transcript;
}

export async function getDebateTranscript(
  id: string
): Promise<DebateTranscriptRow | null> {
  const rows = await sql()`
    select id, session_id, experiment_id, as_of, ticker,
           state, critic_scores, predictions
    from v_debate_transcript
    where id = ${id}
    limit 1
  `;
  const r = rows[0];
  if (!r) return null;
  const transcript = parseTranscript(r.state, r.critic_scores, r.predictions);
  return {
    id: String(r.id),
    session_id: String(r.session_id),
    experiment_id: String(r.experiment_id),
    as_of: String(r.as_of),
    ticker: String(r.ticker),
    transcript: { ...transcript, asOf: transcript.asOf || String(r.as_of) },
  };
}
