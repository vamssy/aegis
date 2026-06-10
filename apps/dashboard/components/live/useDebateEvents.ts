"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import {
  fetchAllDebateEvents,
  subscribeToDebateEvents,
} from "@/lib/realtime/provider";
import { foldEvents, type DebateEvent, type Transcript } from "@/lib/transcript";

export type LiveMode = "live" | "replay";

interface UseDebateEventsResult {
  transcript: Transcript;
  events: DebateEvent[];
  error: string | null;
  done: boolean;
}

/**
 * Subscribes to a debate's event stream (polling provider; Supabase later),
 * dedupes by seq, and folds the events into the shared Transcript model so the
 * live viewer reuses the debate components.
 *
 * In "replay" mode the full event log is fetched once and re-streamed locally
 * with compressed timing (one stage step every `replayStepMs`).
 */
export function useDebateEvents(
  debateId: string | null,
  ticker: string,
  mode: LiveMode,
  replayStepMs = 1200
): UseDebateEventsResult {
  const [events, setEvents] = useState<DebateEvent[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  const seen = useRef<Set<number>>(new Set());

  useEffect(() => {
    setEvents([]);
    setError(null);
    setDone(false);
    seen.current = new Set();
    if (!debateId) return;

    if (mode === "live") {
      const unsubscribe = subscribeToDebateEvents(
        debateId,
        0,
        (fresh) => {
          setEvents((prev) => {
            const add = fresh.filter((e) => !seen.current.has(e.seq));
            for (const e of add) seen.current.add(e.seq);
            return add.length > 0 ? [...prev, ...add] : prev;
          });
        },
        (err) => setError(err.message)
      );
      return unsubscribe;
    }

    // replay: fetch everything, then re-stream with compressed timing
    let cancelled = false;
    const timers: ReturnType<typeof setTimeout>[] = [];
    fetchAllDebateEvents(debateId)
      .then((all) => {
        if (cancelled) return;
        if (all.length === 0) {
          setDone(true);
          return;
        }
        all.forEach((ev, i) => {
          timers.push(
            setTimeout(() => {
              if (cancelled) return;
              if (!seen.current.has(ev.seq)) {
                seen.current.add(ev.seq);
                setEvents((prev) => [...prev, ev]);
              }
              if (i === all.length - 1) setDone(true);
            }, i * replayStepMs)
          );
        });
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(err instanceof Error ? err.message : String(err));
      });

    return () => {
      cancelled = true;
      timers.forEach(clearTimeout);
    };
  }, [debateId, mode, replayStepMs]);

  const transcript = useMemo(() => foldEvents(events, ticker), [events, ticker]);

  return { transcript, events, error, done };
}
