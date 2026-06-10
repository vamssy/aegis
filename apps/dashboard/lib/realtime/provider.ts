"use client";

/**
 * lib/realtime/provider.ts — the realtime seam.
 *
 * Today: HTTP polling against /api/debates/[debateId]/events?since=<seq>
 * (a route handler reading v_debate_events) every 1.5s, deduped by seq.
 *
 * Later (Supabase): replace the body of `subscribeToDebateEvents` with a
 * Supabase Realtime channel subscription:
 *
 *   const channel = supabase
 *     .channel(`debate:${debateId}`)
 *     .on("postgres_changes",
 *         { event: "INSERT", schema: "public", table: "debate_events",
 *           filter: `debate_id=eq.${debateId}` },
 *         (msg) => cb([msg.new as DebateEvent]))
 *     .subscribe();
 *   return () => { supabase.removeChannel(channel); };
 *
 * The contract is identical: events are delivered in ascending `seq` order,
 * starting strictly after `fromSeq`, with no duplicates. Select the
 * implementation via NEXT_PUBLIC_REALTIME_PROVIDER ("poll" | "supabase").
 */

import type { DebateEvent } from "@/lib/transcript";

export type Unsubscribe = () => void;

const POLL_INTERVAL_MS = 1500;

export function subscribeToDebateEvents(
  debateId: string,
  fromSeq: number,
  cb: (events: DebateEvent[]) => void,
  onError?: (err: Error) => void
): Unsubscribe {
  let lastSeq = fromSeq;
  let stopped = false;
  let timer: ReturnType<typeof setTimeout> | null = null;
  let inFlight = false;

  async function poll(): Promise<void> {
    if (stopped || inFlight) return;
    inFlight = true;
    try {
      const res = await fetch(
        `/api/debates/${encodeURIComponent(debateId)}/events?since=${lastSeq}`,
        { cache: "no-store" }
      );
      if (!res.ok) throw new Error(`events fetch failed: ${res.status}`);
      const data = (await res.json()) as { events: DebateEvent[] };
      const fresh = (data.events ?? [])
        .filter((e) => e.seq > lastSeq) // dedupe guard
        .sort((a, b) => a.seq - b.seq);
      if (fresh.length > 0 && !stopped) {
        lastSeq = fresh[fresh.length - 1]!.seq;
        cb(fresh);
      }
    } catch (err) {
      if (!stopped) onError?.(err instanceof Error ? err : new Error(String(err)));
    } finally {
      inFlight = false;
      if (!stopped) timer = setTimeout(poll, POLL_INTERVAL_MS);
    }
  }

  void poll();

  return () => {
    stopped = true;
    if (timer) clearTimeout(timer);
  };
}

/** One-shot fetch of a debate's full event log (used by replay mode). */
export async function fetchAllDebateEvents(debateId: string): Promise<DebateEvent[]> {
  const res = await fetch(
    `/api/debates/${encodeURIComponent(debateId)}/events?since=0`,
    { cache: "no-store" }
  );
  if (!res.ok) throw new Error(`events fetch failed: ${res.status}`);
  const data = (await res.json()) as { events: DebateEvent[] };
  return (data.events ?? []).sort((a, b) => a.seq - b.seq);
}
