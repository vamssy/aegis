import { agentColor } from "@/lib/colors";
import { fmtProb } from "@/lib/format";
import type { Proposal } from "@/lib/transcript";
import { AgentBadge, ProbBadge } from "@/components/ui";
import EvidenceChip from "./EvidenceChip";

export default function ProposalCard({ proposal }: { proposal: Proposal }) {
  const { draft } = proposal;
  return (
    <div
      className="card flex flex-col gap-3 p-4"
      style={{ borderTopColor: agentColor(proposal.agentId), borderTopWidth: 2 }}
    >
      <div className="flex items-center justify-between gap-2">
        <AgentBadge id={proposal.agentId} />
        <div className="flex items-center gap-2">
          {proposal.fabricationFlag ? (
            <span
              className="chip border-rose-700/50 bg-rose-900/20 text-rose-400"
              title="The engine flagged a cited number with no tool-result trace."
            >
              ⚠ fabrication flag
            </span>
          ) : null}
          <ProbBadge p={draft.probability} direction={draft.direction} />
        </div>
      </div>

      <div className="text-xs text-ink-400">
        {draft.claim_type === "TOUCH_WITHIN_HORIZON" ? "touches" : "closes"}{" "}
        <span className="text-ink-200">
          {draft.direction} {draft.threshold_pct > 0 ? "+" : ""}
          {draft.threshold_pct}%
        </span>{" "}
        of reference within{" "}
        <span className="text-ink-200">{draft.horizon_days} trading days</span> — stated p
        = {fmtProb(draft.probability)}
      </div>

      <p className="text-sm leading-relaxed text-ink-200">{proposal.thesis}</p>

      {proposal.reflectionNote ? (
        <div className="rounded-lg border border-emerald-800/40 bg-emerald-900/10 px-3 py-2 text-xs text-emerald-300">
          <span className="font-semibold">Reflection applied: </span>
          {proposal.reflectionNote}
        </div>
      ) : null}

      <div className="flex flex-wrap gap-1.5">
        {draft.evidence.map((e, i) => (
          <EvidenceChip key={`${e.source_ref}-${i}`} evidence={e} />
        ))}
      </div>
    </div>
  );
}
