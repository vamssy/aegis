import { agentColor, agentName } from "@/lib/colors";
import type { Rebuttal } from "@/lib/transcript";

function SeverityBadge({ severity }: { severity: number }) {
  const cls =
    severity >= 4
      ? "border-rose-700/50 bg-rose-900/20 text-rose-400"
      : severity >= 3
        ? "border-amber-700/50 bg-amber-900/20 text-amber-400"
        : "border-ink-600 bg-ink-800 text-ink-300";
  return (
    <span className={`chip ${cls}`} title="Attack severity, 1 (mild) – 5 (thesis-breaking)">
      severity {severity}/5
    </span>
  );
}

export default function RebuttalThread({ rebuttals }: { rebuttals: Rebuttal[] }) {
  if (rebuttals.length === 0) {
    return <div className="text-sm text-ink-400">No rebuttals recorded.</div>;
  }
  return (
    <div className="flex flex-col gap-2">
      {rebuttals.map((r, i) => (
        <div key={i} className="card flex flex-col gap-2 p-3">
          <div className="flex flex-wrap items-center gap-2 text-sm">
            <span className="font-semibold" style={{ color: agentColor(r.attacker) }}>
              {agentName(r.attacker)}
            </span>
            <span className="text-ink-400" aria-hidden>
              ⟶
            </span>
            <span className="font-semibold" style={{ color: agentColor(r.targetAgent) }}>
              {agentName(r.targetAgent)}
            </span>
            <SeverityBadge severity={r.severity} />
            <span
              className="chip max-w-[18rem] border-rose-800/40 bg-rose-900/10 text-rose-300"
              title="The evidence item under attack"
            >
              targets: <span className="truncate font-mono">{r.targetEvidenceRef}</span>
            </span>
          </div>
          <p className="text-sm leading-relaxed text-ink-200">{r.attack}</p>
        </div>
      ))}
    </div>
  );
}
