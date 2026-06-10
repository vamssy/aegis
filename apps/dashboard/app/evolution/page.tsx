import { AgentBadge, EmptyState, SectionTitle } from "@/components/ui";
import { listAllPromptVersions, listEvolutionReports } from "@/lib/data/evolution";
import { resolveExperiment } from "@/lib/experiment";
import { fmtDate, fmtSigned, fmtMetric } from "@/lib/format";

export const dynamic = "force-dynamic";

function VerdictBadge({ verdict }: { verdict: string }) {
  const styles: Record<string, string> = {
    deployed: "border-emerald-700/50 bg-emerald-900/20 text-emerald-400",
    rejected: "border-rose-700/50 bg-rose-900/20 text-rose-400",
    pending: "border-sky-700/50 bg-sky-900/20 text-sky-400",
  };
  return (
    <span className={`chip ${styles[verdict] ?? "border-ink-600 bg-ink-800 text-ink-300"}`}>
      {verdict}
    </span>
  );
}

export default async function EvolutionPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  await searchParams; // experiment param preserved by nav; reports span experiments
  const [reports, versions] = await Promise.all([
    listEvolutionReports(),
    listAllPromptVersions(),
  ]);

  return (
    <div className="mx-auto max-w-5xl">
      <SectionTitle sub="Prompt evolution A/B reports: a candidate prompt is deployed only if its Brier improvement's 90% CI excludes zero on a held-out replay arm.">
        Evolution reports
      </SectionTitle>

      {reports.length === 0 ? (
        <EmptyState
          title="No evolution experiments have been run yet."
          hint="When the self-improvement loop proposes a prompt change, the A/B harness writes a report here with the Brier delta, its confidence interval, and a deploy/reject verdict."
        />
      ) : (
        <div className="flex flex-col gap-3">
          {reports.map((r) => (
            <div key={r.id} className="card flex flex-col gap-2 p-4">
              <div className="flex flex-wrap items-center gap-3">
                <AgentBadge id={r.agent_id} />
                <span className="font-mono text-xs text-ink-300">
                  {r.old_version} <span className="text-ink-400">→</span> {r.new_version}
                </span>
                <VerdictBadge verdict={r.verdict} />
                <span className="ml-auto font-mono text-[10px] text-ink-400">
                  {fmtDate(r.created_at)}
                </span>
              </div>
              <div className="flex flex-wrap items-center gap-4 text-xs text-ink-300">
                <span>
                  Brier Δ (control − treatment):{" "}
                  <span
                    className={`font-mono font-semibold ${
                      (r.brier_delta ?? 0) > 0 ? "text-emerald-400" : "text-rose-400"
                    }`}
                  >
                    {fmtSigned(r.brier_delta)}
                  </span>
                </span>
                <span>
                  90% CI:{" "}
                  <span className="font-mono">
                    [{fmtMetric(r.ci_low)}, {fmtMetric(r.ci_high)}]
                  </span>
                </span>
                <span>
                  n: <span className="font-mono">{r.n_control}</span> control /{" "}
                  <span className="font-mono">{r.n_treatment}</span> treatment
                </span>
                <span className="text-ink-400">
                  {r.control_experiment} vs {r.treatment_experiment}
                </span>
              </div>
            </div>
          ))}
        </div>
      )}

      <SectionTitle sub="All prompt versions across agents, newest first (sha-identified, parent-linked).">
        Prompt versions
      </SectionTitle>
      {versions.length === 0 ? (
        <EmptyState title="No prompt versions recorded." />
      ) : (
        <div className="card divide-y divide-ink-800">
          {versions.map((v) => (
            <div key={v.id} className="flex items-center gap-3 px-4 py-2.5">
              <AgentBadge id={v.agent_id} />
              <span className="font-mono text-xs text-ink-200">{v.id}</span>
              <span className="flex-1 truncate text-xs text-ink-400">
                {v.change_note ?? (v.parent_id ? `evolved from ${v.parent_id}` : "initial version")}
              </span>
              <span className="font-mono text-[10px] text-ink-400">{fmtDate(v.created_at)}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
