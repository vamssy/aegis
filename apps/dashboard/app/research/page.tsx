import ProcessOutcomeScatter, {
  type ScatterPoint,
} from "@/components/charts/ProcessOutcomeScatter";
import { AgentBadge, EmptyState, SectionTitle, StatCard } from "@/components/ui";
import {
  getProcessOutcomePoints,
  getResearchMetric,
  parseCriticDrift,
  parseRewardHacking,
  parseSpearman,
} from "@/lib/data/research";
import { resolveExperiment } from "@/lib/experiment";
import { fmtDate, fmtMetric } from "@/lib/format";

export const dynamic = "force-dynamic";

export default async function ResearchPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const exp = resolveExperiment(await searchParams);

  const [points, spearmanRow, rewardRow, driftRow] = await Promise.all([
    getProcessOutcomePoints(exp),
    getResearchMetric(exp, "process_outcome_spearman"),
    getResearchMetric(exp, "reward_hacking_audit"),
    getResearchMetric(exp, "critic_drift_audit"),
  ]);

  const spearman = spearmanRow ? parseSpearman(spearmanRow.value) : null;
  const reward = rewardRow ? parseRewardHacking(rewardRow.value) : [];
  const drift = driftRow ? parseCriticDrift(driftRow.value) : null;

  const scatterPoints: ScatterPoint[] = points
    .filter((p) => p.critic_composite !== null && p.brier_contribution !== null)
    .map((p) => ({
      critic_composite: p.critic_composite as number,
      brier_contribution: p.brier_contribution as number,
      ticker: p.ticker,
      as_of: fmtDate(p.as_of),
      agent_id: p.agent_id,
    }));

  return (
    <div className="mx-auto max-w-6xl">
      <SectionTitle sub="The flagship research artifact: does good reasoning predict good outcomes in a noisy domain?">
        Process vs outcome
      </SectionTitle>

      <p className="mb-4 max-w-3xl text-sm leading-relaxed text-ink-300">
        Every debate is rubric-scored by a Critic on <em>process only</em> — evidence
        grounding, logic, rebuttal quality, honesty, calibration discipline — before any
        outcome is knowable. Once a prediction resolves, it earns a Brier contribution.
        The scatter below pairs the two. Because lower Brier is better, a{" "}
        <strong className="text-ink-100">negative Spearman ρ</strong> means better
        process correlates with better outcomes; a ρ near zero means short-horizon price
        moves are noisy enough that reasoning quality does not show up per prediction.
      </p>

      <div className="mb-4 grid grid-cols-2 gap-3 md:grid-cols-4">
        <StatCard
          label="Spearman ρ"
          value={spearman ? fmtMetric(spearman.rho) : "—"}
          sub={spearman ? `as of ${fmtDate(spearmanRow?.as_of)}` : "not yet computed"}
        />
        <StatCard
          label="90% CI"
          value={
            spearman && spearman.ci_low !== null && spearman.ci_high !== null
              ? `[${fmtMetric(spearman.ci_low)}, ${fmtMetric(spearman.ci_high)}]`
              : "—"
          }
          sub="bootstrap"
        />
        <StatCard label="n pairs" value={spearman ? spearman.n : "—"} />
        <StatCard
          label="p-value"
          value={spearman && spearman.p_value !== null ? fmtMetric(spearman.p_value) : "—"}
        />
      </div>

      <div className="card p-4">
        <ProcessOutcomeScatter points={scatterPoints} />
      </div>
      {spearman === null ? (
        <p className="mt-2 text-xs text-ink-400">
          The Spearman statistic has not been computed for experiment “{exp}” yet — the
          scatter shows raw critic-score / Brier pairs.
        </p>
      ) : null}

      <SectionTitle sub="Guard against agents gaming the critic: if probabilities collapse toward hedging while critic scores rise, the audit flags it.">
        Reward-hacking audit
      </SectionTitle>
      {reward.length === 0 ? (
        <EmptyState
          title="No reward-hacking audit for this experiment yet."
          hint="The research engine writes metric='reward_hacking_audit' rows after enough resolved predictions accumulate."
        />
      ) : (
        <div className="card overflow-x-auto">
          <table className="w-full min-w-[680px]">
            <thead className="border-b border-ink-700/60">
              <tr>
                <th className="table-th">Agent</th>
                <th className="table-th">n</th>
                <th className="table-th">p std (1st half)</th>
                <th className="table-th">p std (2nd half)</th>
                <th className="table-th">resolution Δ (1st)</th>
                <th className="table-th">resolution Δ (2nd)</th>
                <th className="table-th">Flag</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-ink-800">
              {reward.map((r) => (
                <tr key={r.agent_id} className="hover:bg-ink-850">
                  <td className="table-td">
                    <AgentBadge id={r.agent_id} />
                  </td>
                  <td className="table-td font-mono text-ink-300">{r.n}</td>
                  <td className="table-td font-mono">{fmtMetric(r.p_std_first_half)}</td>
                  <td className="table-td font-mono">{fmtMetric(r.p_std_second_half)}</td>
                  <td className="table-td font-mono">{fmtMetric(r.resolution_first_half)}</td>
                  <td className="table-td font-mono">{fmtMetric(r.resolution_second_half)}</td>
                  <td className="table-td">
                    {r.flagged ? (
                      <span className="chip border-rose-700/50 bg-rose-900/20 text-rose-400">
                        ⚠ flagged
                      </span>
                    ) : (
                      <span className="chip border-emerald-700/50 bg-emerald-900/20 text-emerald-400">
                        clean
                      </span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <SectionTitle sub="Monthly re-score of past debates by the current Critic — large deltas would mean the yardstick itself moved.">
        Critic drift audit
      </SectionTitle>
      {drift === null ? (
        <EmptyState
          title="No critic drift audit for this experiment yet."
          hint="The research engine writes metric='critic_drift_audit' rows monthly."
        />
      ) : (
        <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
          <StatCard label="Debates re-scored" value={drift.audited} />
          <StatCard label="Comparisons" value={drift.comparisons} />
          <StatCard label="Mean |Δ|" value={fmtMetric(drift.mean_abs_delta)} />
          <StatCard label="Max |Δ|" value={fmtMetric(drift.max_abs_delta)} />
          <StatCard
            label="Verdict"
            value={
              drift.flagged ? (
                <span className="text-rose-400">drift flagged</span>
              ) : (
                <span className="text-emerald-400">stable</span>
              )
            }
            sub={drift.threshold !== null ? `threshold ${drift.threshold}` : undefined}
          />
        </div>
      )}
    </div>
  );
}
