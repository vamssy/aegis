import { agentColor } from "@/lib/colors";
import type { CriticScore } from "@/lib/transcript";
import { AgentBadge } from "@/components/ui";

const RUBRIC_ORDER = [
  "evidence_grounding",
  "logical_coherence",
  "rebuttal_quality",
  "intellectual_honesty",
  "calibration_discipline",
];

function dimLabel(dim: string): string {
  return dim.replace(/_/g, " ");
}

export default function CriticScorecard({
  score,
  fabricationFlag = false,
}: {
  score: CriticScore;
  fabricationFlag?: boolean;
}) {
  const color = agentColor(score.agentId);
  const dims = [
    ...RUBRIC_ORDER.filter((d) => d in score.rubric),
    ...Object.keys(score.rubric).filter((d) => !RUBRIC_ORDER.includes(d)),
  ];

  return (
    <div className="card flex flex-col gap-3 p-4">
      <div className="flex items-center justify-between gap-2">
        <AgentBadge id={score.agentId} />
        <div className="flex items-center gap-2">
          {fabricationFlag ? (
            <span
              className="chip border-rose-700/50 bg-rose-900/20 text-rose-400"
              title="A cited number lacked a tool-result trace."
            >
              ⚠ fabrication
            </span>
          ) : null}
          <span className="rounded-lg border border-ink-600 bg-ink-800 px-2 py-0.5 font-mono text-sm font-semibold">
            {score.composite.toFixed(1)}/5
          </span>
        </div>
      </div>

      <div className="flex flex-col gap-2">
        {dims.map((dim) => {
          const item = score.rubric[dim];
          if (!item) return null;
          return (
            <div key={dim}>
              <div className="mb-1 flex items-center justify-between text-xs">
                <span className="capitalize text-ink-300">{dimLabel(dim)}</span>
                <span className="font-mono text-ink-200">{item.score}/5</span>
              </div>
              <div className="h-1.5 w-full overflow-hidden rounded-full bg-ink-700/60">
                <div
                  className="h-full rounded-full"
                  style={{
                    width: `${(item.score / 5) * 100}%`,
                    backgroundColor: color,
                  }}
                />
              </div>
              <p className="mt-1 text-[11px] leading-snug text-ink-400">
                {item.justification}
              </p>
            </div>
          );
        })}
      </div>

      {score.criticModel ? (
        <div className="text-[10px] text-ink-400">
          judge: <span className="font-mono">{score.criticModel}</span>
        </div>
      ) : null}
    </div>
  );
}
