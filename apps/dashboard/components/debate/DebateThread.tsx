import type { Transcript } from "@/lib/transcript";
import { SectionTitle } from "@/components/ui";
import CriticScorecard from "./CriticScorecard";
import HouseMemo from "./HouseMemo";
import OutcomeStamp from "./OutcomeStamp";
import ProposalCard from "./ProposalCard";
import RebuttalThread from "./RebuttalThread";
import RevisionNotes from "./RevisionNotes";

/**
 * The full debate protocol, in order: propose → rebut → revise → critique →
 * synthesize → outcome. Reused verbatim by the live viewer (which feeds it a
 * partially-folded Transcript as events stream in).
 */
export default function DebateThread({
  transcript,
  live = false,
}: {
  transcript: Transcript;
  live?: boolean;
}) {
  const fabricationByAgent = new Map(
    transcript.revisions.map((r) => [r.agentId, r.fabricationFlag])
  );
  for (const p of transcript.proposals) {
    if (p.fabricationFlag) fabricationByAgent.set(p.agentId, true);
  }

  return (
    <div>
      <SectionTitle sub="Each analyst proposes independently — no visibility of peers.">
        1 · Proposals
      </SectionTitle>
      {transcript.proposals.length === 0 ? (
        <WaitingCard live={live} stage="proposals" />
      ) : (
        <div className="grid gap-3 lg:grid-cols-3">
          {transcript.proposals.map((p) => (
            <ProposalCard key={p.agentId} proposal={p} />
          ))}
        </div>
      )}

      <SectionTitle sub="Each analyst attacks the single weakest evidence item in each peer's thesis.">
        2 · Cross-examination
      </SectionTitle>
      {transcript.rebuttals.length === 0 ? (
        <WaitingCard live={live} stage="rebuttals" />
      ) : (
        <RebuttalThread rebuttals={transcript.rebuttals} />
      )}

      <SectionTitle sub="Analysts accept or reject each attack, then commit a final probability.">
        3 · Revise &amp; commit
      </SectionTitle>
      {transcript.revisions.length === 0 ? (
        <WaitingCard live={live} stage="revisions" />
      ) : (
        <RevisionNotes revisions={transcript.revisions} />
      )}

      <SectionTitle sub="Process-only rubric, scored before any outcome is knowable.">
        4 · Critic scorecards
      </SectionTitle>
      {transcript.criticScores.length === 0 ? (
        <WaitingCard live={live} stage="critic scores" />
      ) : (
        <div className="grid gap-3 lg:grid-cols-3">
          {transcript.criticScores
            .filter((c) => c.agentId !== "house")
            .map((c) => (
              <CriticScorecard
                key={c.agentId}
                score={c}
                fabricationFlag={fabricationByAgent.get(c.agentId) ?? false}
              />
            ))}
        </div>
      )}

      <SectionTitle sub="Deterministic inverse-Brier weighted ensemble on the aligned claim; the memo is presentation-only.">
        5 · House view
      </SectionTitle>
      {transcript.house ? (
        <HouseMemo house={transcript.house} />
      ) : (
        <WaitingCard live={live} stage="house synthesis" />
      )}

      {transcript.predictions.length > 0 ? (
        <>
          <SectionTitle sub="Committed predictions verified against actual prices by the resolution engine.">
            6 · Outcomes
          </SectionTitle>
          <div className="grid gap-2 lg:grid-cols-2">
            {transcript.predictions.map((p) => (
              <OutcomeStamp key={p.id} prediction={p} />
            ))}
          </div>
        </>
      ) : null}

      {transcript.errors.length > 0 ? (
        <div className="mt-6 rounded-lg border border-rose-800/40 bg-rose-900/10 p-3 text-xs text-rose-300">
          <div className="mb-1 font-semibold">Engine errors logged in this debate:</div>
          <ul className="list-inside list-disc">
            {transcript.errors.map((e, i) => (
              <li key={i}>{e}</li>
            ))}
          </ul>
        </div>
      ) : null}
    </div>
  );
}

function WaitingCard({ live, stage }: { live: boolean; stage: string }) {
  return (
    <div className="card px-4 py-6 text-center text-sm text-ink-400">
      {live ? (
        <span className="inline-flex items-center gap-2">
          <span className="h-2 w-2 animate-pulse rounded-full bg-sky-400" />
          waiting for {stage}…
        </span>
      ) : (
        <>No {stage} recorded for this debate.</>
      )}
    </div>
  );
}
