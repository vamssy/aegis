"use client";

import { useMemo, useState } from "react";
import DebateThread from "@/components/debate/DebateThread";
import { useDebateEvents, type LiveMode } from "./useDebateEvents";

export interface LiveSessionOption {
  id: string;
  as_of: string;
  status: string;
  debates: { id: string; ticker: string }[];
}

export default function LiveViewer({
  runningSessions,
  latestSession,
}: {
  runningSessions: LiveSessionOption[];
  latestSession: LiveSessionOption | null;
}) {
  const hasLive = runningSessions.length > 0;
  const mode: LiveMode = hasLive ? "live" : "replay";

  const sessions = hasLive ? runningSessions : latestSession ? [latestSession] : [];
  const [sessionId, setSessionId] = useState<string | null>(sessions[0]?.id ?? null);
  const session = useMemo(
    () => sessions.find((s) => s.id === sessionId) ?? sessions[0] ?? null,
    [sessions, sessionId]
  );

  const [debateId, setDebateId] = useState<string | null>(
    session?.debates[0]?.id ?? null
  );
  const activeDebate =
    session?.debates.find((d) => d.id === debateId) ?? session?.debates[0] ?? null;

  // replay restarts when the user picks another debate (key on debate id)
  const { transcript, events, error, done } = useDebateEvents(
    activeDebate?.id ?? null,
    activeDebate?.ticker ?? "",
    mode
  );

  if (!session) {
    return (
      <div className="card px-6 py-12 text-center text-sm text-ink-400">
        No running sessions and no completed session to replay in this experiment.
      </div>
    );
  }

  return (
    <div>
      <div className="mb-4 flex flex-wrap items-center gap-3">
        {hasLive ? (
          <span className="chip border-sky-700/50 bg-sky-900/20 text-sky-400">
            <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-sky-400" /> live —
            polling every 1.5s
          </span>
        ) : (
          <span className="chip border-ink-600 bg-ink-800 text-ink-300">
            replay mode — no session is running; re-streaming the latest session&rsquo;s
            event log with compressed timing
          </span>
        )}

        <label className="flex items-center gap-2 text-xs text-ink-300">
          session
          <select
            value={session.id}
            onChange={(e) => {
              setSessionId(e.target.value);
              const next = sessions.find((s) => s.id === e.target.value);
              setDebateId(next?.debates[0]?.id ?? null);
            }}
            className="rounded-lg border border-ink-600 bg-ink-800 px-2 py-1.5 text-sm text-ink-100"
          >
            {sessions.map((s) => (
              <option key={s.id} value={s.id}>
                {s.as_of} ({s.status})
              </option>
            ))}
          </select>
        </label>

        <label className="flex items-center gap-2 text-xs text-ink-300">
          debate
          <select
            value={activeDebate?.id ?? ""}
            onChange={(e) => setDebateId(e.target.value)}
            className="rounded-lg border border-ink-600 bg-ink-800 px-2 py-1.5 font-mono text-sm text-ink-100"
          >
            {session.debates.map((d) => (
              <option key={d.id} value={d.id}>
                {d.ticker}
              </option>
            ))}
          </select>
        </label>

        {mode === "replay" && done && events.length > 0 ? (
          <span className="text-xs text-ink-400">replay finished</span>
        ) : null}
      </div>

      {error ? (
        <div className="mb-4 rounded-lg border border-rose-800/40 bg-rose-900/10 px-3 py-2 text-xs text-rose-300">
          stream error: {error} (retrying)
        </div>
      ) : null}

      {events.length === 0 ? (
        <div className="card px-6 py-12 text-center text-sm text-ink-400">
          {mode === "live" ? (
            <span className="inline-flex items-center gap-2">
              <span className="h-2 w-2 animate-pulse rounded-full bg-sky-400" />
              waiting for debate events…
            </span>
          ) : done ? (
            <>
              No debate_events were recorded for this debate — the event stream is only
              written while the engine runs. Open the{" "}
              <a
                href={`/debates/${activeDebate?.id ?? ""}`}
                className="text-agent-technical underline-offset-2 hover:underline"
              >
                final transcript
              </a>{" "}
              instead.
            </>
          ) : (
            "loading event log…"
          )}
        </div>
      ) : (
        <DebateThread transcript={transcript} live />
      )}
    </div>
  );
}
