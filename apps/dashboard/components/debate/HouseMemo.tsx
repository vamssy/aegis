import { agentColor, agentName } from "@/lib/colors";
import { fmtProb } from "@/lib/format";
import type { HouseView } from "@/lib/transcript";
import { ProbBadge } from "@/components/ui";

export default function HouseMemo({ house }: { house: HouseView }) {
  const weights = Object.entries(house.weights).sort(([a], [b]) => a.localeCompare(b));
  const totalWeight = weights.reduce((s, [, w]) => s + w, 0) || 1;

  return (
    <div
      className="card flex flex-col gap-3 p-4"
      style={{ borderTopColor: agentColor("house"), borderTopWidth: 2 }}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-sm font-semibold" style={{ color: agentColor("house") }}>
          House view
        </span>
        <ProbBadge p={house.probability} direction={house.claim?.direction} />
      </div>

      {house.claim ? (
        <div className="text-xs text-ink-400">
          aligned claim:{" "}
          <span className="text-ink-200">
            {house.claim.claim_type === "TOUCH_WITHIN_HORIZON" ? "touches" : "closes"}{" "}
            {house.claim.direction} {house.claim.threshold_pct > 0 ? "+" : ""}
            {house.claim.threshold_pct}% within {house.claim.horizon_days} trading days
          </span>
        </div>
      ) : null}

      <p className="text-sm leading-relaxed text-ink-200">{house.memo}</p>

      {weights.length > 0 ? (
        <div>
          <div className="mb-1 text-[11px] uppercase tracking-wider text-ink-400">
            calibration weights
          </div>
          <div className="flex h-3 w-full overflow-hidden rounded-full">
            {weights.map(([agentId, w]) => (
              <div
                key={agentId}
                className="h-full"
                style={{
                  width: `${(w / totalWeight) * 100}%`,
                  backgroundColor: agentColor(agentId),
                }}
                title={`${agentName(agentId)}: ${(w * 100).toFixed(1)}%`}
              />
            ))}
          </div>
          <div className="mt-1.5 flex flex-wrap gap-3 text-[11px] text-ink-300">
            {weights.map(([agentId, w]) => (
              <span key={agentId} className="inline-flex items-center gap-1">
                <span
                  className="inline-block h-2 w-2 rounded-full"
                  style={{ backgroundColor: agentColor(agentId) }}
                />
                {agentName(agentId)} {((w / totalWeight) * 100).toFixed(0)}%
                {house.alignedProbabilities[agentId] !== undefined ? (
                  <span className="text-ink-400">
                    (p={fmtProb(house.alignedProbabilities[agentId] ?? null)})
                  </span>
                ) : null}
              </span>
            ))}
          </div>
        </div>
      ) : null}
    </div>
  );
}
