import Link from "next/link";
import ImprovementChart, {
  type ImprovementChartPoint,
} from "@/components/charts/ImprovementChart";
import Sparkline from "@/components/charts/Sparkline";
import { EmptyState, InsufficientData, MIN_N, SectionTitle } from "@/components/ui";
import { agentColor, agentName } from "@/lib/colors";
import {
  getImprovementSeries,
  getScoreboard,
  type ImprovementPoint,
} from "@/lib/data/scoreboard";
import { resolveExperiment, withExp } from "@/lib/experiment";
import { fmtDate, fmtMetric, fmtSignedPct } from "@/lib/format";

export const dynamic = "force-dynamic";

function shapeImprovement(points: ImprovementPoint[]): ImprovementChartPoint[] {
  const byDate = new Map<string, ImprovementChartPoint>();
  for (const p of points) {
    const date = fmtDate(p.as_of);
    let row = byDate.get(date);
    if (!row) {
      row = {
        as_of: date,
        technical: null,
        fundamental: null,
        sentiment: null,
        house: null,
        baserate: null,
        house_ci: null,
      };
      byDate.set(date, row);
    }
    if (p.agent_id === "technical") row.technical = p.brier;
    if (p.agent_id === "fundamental") row.fundamental = p.brier;
    if (p.agent_id === "sentiment") row.sentiment = p.brier;
    if (p.agent_id === "house") {
      row.house = p.brier;
      row.baserate = p.vs_baseline_baserate;
      if (p.ci_low !== null && p.ci_high !== null) {
        row.house_ci = [p.ci_low, p.ci_high];
      }
    }
  }
  return [...byDate.values()].sort((a, b) => a.as_of.localeCompare(b.as_of));
}

/** Skill vs base-rate baseline: 1 - brier/baseline, shown as ±%. */
function skill(brier: number | null, baseline: number | null): number | null {
  if (brier === null || baseline === null || baseline === 0) return null;
  return 1 - brier / baseline;
}

export default async function ScoreboardPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const exp = resolveExperiment(await searchParams);
  const [rows, series] = await Promise.all([
    getScoreboard(exp),
    getImprovementSeries(exp),
  ]);

  return (
    <div className="mx-auto max-w-6xl">
      <SectionTitle sub={`Rolling 30-prediction window · experiment ${exp} · as of ${rows[0] ? fmtDate(rows[0].as_of) : "—"}`}>
        Leaderboard
      </SectionTitle>

      {rows.length === 0 ? (
        <EmptyState
          title="No scores yet for this experiment."
          hint="Run a replay or live session, then the scoring engine will populate agent_scores."
        />
      ) : (
        <div className="card overflow-x-auto">
          <table className="w-full min-w-[760px]">
            <thead className="border-b border-ink-700/60">
              <tr>
                <th className="table-th">Agent</th>
                <th className="table-th">Brier ↓</th>
                <th className="table-th">ECE</th>
                <th className="table-th">n</th>
                <th className="table-th">Trend</th>
                <th className="table-th" title="1 − Brier / base-rate-baseline Brier. Positive = beating the base-rate forecaster.">
                  Skill vs base rate
                </th>
                <th className="table-th" title="Bootstrap 90% confidence interval on the rolling Brier">
                  90% CI
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-ink-800">
              {rows.map((r) => {
                const insufficient = r.n < MIN_N;
                const sk = skill(r.brier, r.vs_baseline_baserate);
                return (
                  <tr key={r.agent_id} className="hover:bg-ink-850">
                    <td className="table-td">
                      <Link
                        href={withExp(`/agents/${r.agent_id}`, exp)}
                        className="inline-flex items-center gap-2 font-semibold hover:underline"
                      >
                        <span
                          className="inline-block h-2.5 w-2.5 rounded-full"
                          style={{ backgroundColor: agentColor(r.agent_id) }}
                        />
                        {agentName(r.agent_id)}
                      </Link>
                    </td>
                    <td className="table-td font-mono">
                      {insufficient ? <InsufficientData n={r.n} /> : fmtMetric(r.brier)}
                    </td>
                    <td className="table-td font-mono">
                      {insufficient ? <InsufficientData n={r.n} /> : fmtMetric(r.ece)}
                    </td>
                    <td className="table-td font-mono text-ink-300">{r.n}</td>
                    <td className="table-td">
                      <Sparkline points={r.spark} color={agentColor(r.agent_id)} />
                    </td>
                    <td className="table-td font-mono">
                      {insufficient ? (
                        <InsufficientData n={r.n} />
                      ) : sk === null ? (
                        "—"
                      ) : (
                        <span className={sk >= 0 ? "text-emerald-400" : "text-rose-400"}>
                          {fmtSignedPct(sk)}
                        </span>
                      )}
                    </td>
                    <td className="table-td font-mono text-ink-300">
                      {insufficient ? (
                        <InsufficientData n={r.n} />
                      ) : (
                        `[${fmtMetric(r.ci_low)}, ${fmtMetric(r.ci_high)}]`
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}

      <SectionTitle sub="The project's central question, plotted: do the agents get better over time? Dashed gray lines are the baselines they must beat. Shaded band = House 90% bootstrap CI.">
        Improvement chart
      </SectionTitle>
      <div className="card p-4">
        <ImprovementChart data={shapeImprovement(series)} />
      </div>
    </div>
  );
}
