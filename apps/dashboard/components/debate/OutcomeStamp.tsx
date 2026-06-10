import { fmtDate, fmtMetric, fmtProb } from "@/lib/format";
import type { PredictionRecord } from "@/lib/transcript";
import { AgentBadge } from "@/components/ui";

function brierContribution(p: PredictionRecord): number | null {
  if (p.probability === null) return null;
  if (p.outcome === "TRUE") return Math.pow(p.probability - 1, 2);
  if (p.outcome === "FALSE") return Math.pow(p.probability, 2);
  return null;
}

function Stamp({ outcome }: { outcome: PredictionRecord["outcome"] }) {
  if (outcome === "TRUE")
    return (
      <span className="rotate-[-6deg] rounded border-2 border-emerald-500 px-2 py-0.5 font-mono text-sm font-bold tracking-widest text-emerald-400">
        TRUE
      </span>
    );
  if (outcome === "FALSE")
    return (
      <span className="rotate-[-6deg] rounded border-2 border-rose-500 px-2 py-0.5 font-mono text-sm font-bold tracking-widest text-rose-400">
        FALSE
      </span>
    );
  if (outcome === "VOID")
    return (
      <span className="rotate-[-6deg] rounded border-2 border-ink-400 px-2 py-0.5 font-mono text-sm font-bold tracking-widest text-ink-300">
        VOID
      </span>
    );
  return (
    <span className="rounded border border-sky-700/60 bg-sky-900/20 px-2 py-0.5 font-mono text-xs font-semibold text-sky-300">
      PENDING
    </span>
  );
}

export default function OutcomeStamp({ prediction }: { prediction: PredictionRecord }) {
  const bc = brierContribution(prediction);
  return (
    <div className="card flex items-center justify-between gap-3 px-4 py-3">
      <div className="flex min-w-0 flex-col gap-1">
        <div className="flex flex-wrap items-center gap-2">
          <AgentBadge id={prediction.agentId} />
          <span className="font-mono text-sm text-ink-200">
            p={fmtProb(prediction.probability)}
          </span>
          <span className="text-xs text-ink-400">
            {prediction.direction} {prediction.thresholdPct !== null && prediction.thresholdPct > 0 ? "+" : ""}
            {prediction.thresholdPct}% / {prediction.horizonDays}d
          </span>
        </div>
        <div className="text-xs text-ink-400">
          {prediction.outcome === null ? (
            <>resolves {fmtDate(prediction.resolveOn)}</>
          ) : (
            <>
              {prediction.actualValue !== null ? (
                <>
                  actual{" "}
                  <span className="font-mono text-ink-200">
                    {prediction.actualValue.toFixed(2)}
                  </span>
                  {" · "}
                </>
              ) : null}
              {bc !== null ? (
                <>
                  Brier contribution{" "}
                  <span className="font-mono text-ink-200">{fmtMetric(bc)}</span>
                  {" · "}
                </>
              ) : null}
              resolved {fmtDate(prediction.resolvedAt)}
            </>
          )}
        </div>
      </div>
      <Stamp outcome={prediction.outcome} />
    </div>
  );
}
