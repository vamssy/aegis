import { agentColor } from "@/lib/colors";
import { fmtProb } from "@/lib/format";
import { agentName } from "@/lib/colors";
import type { Revision } from "@/lib/transcript";
import { AgentBadge } from "@/components/ui";

function DeltaArrow({ pInitial, pFinal }: { pInitial: number | null; pFinal: number | null }) {
  if (pInitial === null || pFinal === null) {
    return <span className="text-ink-400">—</span>;
  }
  const delta = pFinal - pInitial;
  const cls =
    Math.abs(delta) < 1e-9
      ? "text-ink-300"
      : delta > 0
        ? "text-emerald-400"
        : "text-rose-400";
  return (
    <span className="inline-flex items-center gap-1.5 font-mono text-sm">
      <span className="text-ink-300">{fmtProb(pInitial)}</span>
      <span className={cls} aria-hidden>
        →
      </span>
      <span className="font-semibold text-ink-100">{fmtProb(pFinal)}</span>
      <span className={`${cls} text-xs`}>
        ({delta >= 0 ? "+" : ""}
        {(delta * 100).toFixed(1)} pts)
      </span>
    </span>
  );
}

export default function RevisionNotes({ revisions }: { revisions: Revision[] }) {
  if (revisions.length === 0) {
    return <div className="text-sm text-ink-400">No revisions recorded.</div>;
  }
  return (
    <div className="grid gap-3 lg:grid-cols-3">
      {revisions.map((rev) => (
        <div
          key={rev.agentId}
          className="card flex flex-col gap-2.5 p-4"
          style={{ borderTopColor: agentColor(rev.agentId), borderTopWidth: 2 }}
        >
          <div className="flex items-center justify-between">
            <AgentBadge id={rev.agentId} />
            <DeltaArrow pInitial={rev.pInitial} pFinal={rev.pFinal} />
          </div>
          <p className="text-xs leading-relaxed text-ink-300">{rev.revisionNote}</p>
          <div className="flex flex-col gap-1.5">
            {rev.responses.map((resp, i) => (
              <div
                key={i}
                className={`rounded-lg border px-2.5 py-1.5 text-xs leading-relaxed ${
                  resp.accepted
                    ? "border-emerald-800/40 bg-emerald-900/10 text-emerald-300"
                    : "border-ink-700/60 bg-ink-850 text-ink-300"
                }`}
              >
                <span className="font-semibold">
                  {resp.accepted ? "✓ accepted" : "✕ rejected"}
                </span>{" "}
                <span className="text-ink-400">
                  ({agentName(resp.targetAgent)}&rsquo;s attack)
                </span>{" "}
                — {resp.justification}
              </div>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
}
