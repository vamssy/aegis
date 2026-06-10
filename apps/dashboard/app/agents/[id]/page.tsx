import Link from "next/link";
import { notFound } from "next/navigation";
import BrierBars, { type BrierBarDatum } from "@/components/charts/BrierBars";
import ReliabilityDiagram from "@/components/charts/ReliabilityDiagram";
import {
  AgentBadge,
  EmptyState,
  InsufficientData,
  MIN_N,
  OutcomePill,
  SectionTitle,
  StatCard,
} from "@/components/ui";
import { AGENT_IDS, agentColor, agentName, type AgentId } from "@/lib/colors";
import {
  getAgentCalls,
  getAgentWindow,
  getAgentWindowsByPrefix,
  getPersuadability,
  getPromptVersions,
  getReflections,
  type AgentCallRow,
  type AgentWindowRow,
} from "@/lib/data/agents";
import { resolveExperiment, withExp } from "@/lib/experiment";
import { fmtDate, fmtMetric, fmtProb, fmtSignedPct } from "@/lib/format";

export const dynamic = "force-dynamic";

function windowsToBars(windows: AgentWindowRow[], prefix: string): BrierBarDatum[] {
  return windows.map((w) => ({
    label: w.window_kind.slice(prefix.length).replace(/_/g, " "),
    brier: w.brier,
    n: w.n,
    insufficient: w.n < MIN_N,
  }));
}

function CallsTable({ calls, exp }: { calls: AgentCallRow[]; exp: string }) {
  if (calls.length === 0) {
    return <EmptyState title="No resolved calls yet." />;
  }
  return (
    <div className="card overflow-x-auto">
      <table className="w-full min-w-[640px]">
        <thead className="border-b border-ink-700/60">
          <tr>
            <th className="table-th">Ticker</th>
            <th className="table-th">Date</th>
            <th className="table-th">Claim</th>
            <th className="table-th">p</th>
            <th className="table-th">Outcome</th>
            <th className="table-th">Brier contrib.</th>
            <th className="table-th"></th>
          </tr>
        </thead>
        <tbody className="divide-y divide-ink-800">
          {calls.map((c) => (
            <tr key={c.id} className="hover:bg-ink-850">
              <td className="table-td font-mono font-semibold">{c.ticker}</td>
              <td className="table-td font-mono text-ink-300">{fmtDate(c.as_of)}</td>
              <td className="table-td text-xs text-ink-300">
                {c.direction} {c.threshold_pct !== null && c.threshold_pct > 0 ? "+" : ""}
                {c.threshold_pct}% / {c.horizon_days}d
              </td>
              <td className="table-td font-mono">{fmtProb(c.probability)}</td>
              <td className="table-td">
                <OutcomePill outcome={c.outcome} />
              </td>
              <td className="table-td font-mono">{fmtMetric(c.brier_contribution)}</td>
              <td className="table-td">
                <Link
                  href={withExp(`/debates/${c.debate_id}`, exp)}
                  className="text-xs text-agent-technical hover:underline"
                >
                  transcript →
                </Link>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default async function AgentPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const [{ id }, sp] = await Promise.all([params, searchParams]);
  const exp = resolveExperiment(sp);
  if (!(AGENT_IDS as string[]).includes(id)) notFound();
  const agentId = id as AgentId;
  const color = agentColor(agentId);

  const [alltime, sectors, horizons, persuadability, best, worst, promptVersions, reflections] =
    await Promise.all([
      getAgentWindow(exp, agentId, "alltime"),
      getAgentWindowsByPrefix(exp, agentId, "sector:"),
      getAgentWindowsByPrefix(exp, agentId, "horizon:"),
      getPersuadability(exp, agentId),
      getAgentCalls(exp, agentId, "best", 5),
      getAgentCalls(exp, agentId, "worst", 5),
      getPromptVersions(agentId),
      getReflections(exp, agentId, 12),
    ]);

  const insufficient = (alltime?.n ?? 0) < MIN_N;

  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-6 flex flex-wrap items-center gap-3">
        <span
          className="flex h-12 w-12 items-center justify-center rounded-full text-lg font-bold text-ink-950"
          style={{ backgroundColor: color }}
        >
          {agentName(agentId).slice(0, 1)}
        </span>
        <div>
          <h1 className="text-xl font-bold">{agentName(agentId)}</h1>
          <div className="text-xs text-ink-400">
            {agentId === "house"
              ? "calibration-weighted ensemble (the house view)"
              : `${agentId} analyst`}{" "}
            · experiment {exp}
          </div>
        </div>
      </div>

      {alltime === null ? (
        <EmptyState
          title={`No all-time scores for ${agentName(agentId)} in this experiment yet.`}
        />
      ) : (
        <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
          <StatCard
            label="All-time Brier"
            value={insufficient ? <InsufficientData n={alltime.n} /> : fmtMetric(alltime.brier)}
            sub="lower is better"
          />
          <StatCard
            label="Log loss"
            value={insufficient ? <InsufficientData n={alltime.n} /> : fmtMetric(alltime.log_loss)}
          />
          <StatCard
            label="ECE"
            value={insufficient ? <InsufficientData n={alltime.n} /> : fmtMetric(alltime.ece)}
            sub="calibration error"
          />
          <StatCard label="Resolved (n)" value={alltime.n} sub={`as of ${fmtDate(alltime.as_of)}`} />
          <StatCard
            label="Skill vs base rate"
            value={
              insufficient ? (
                <InsufficientData n={alltime.n} />
              ) : alltime.brier !== null &&
                alltime.vs_baseline_baserate !== null &&
                alltime.vs_baseline_baserate !== 0 ? (
                <span
                  className={
                    1 - alltime.brier / alltime.vs_baseline_baserate >= 0
                      ? "text-emerald-400"
                      : "text-rose-400"
                  }
                >
                  {fmtSignedPct(1 - alltime.brier / alltime.vs_baseline_baserate)}
                </span>
              ) : (
                "—"
              )
            }
          />
        </div>
      )}

      <div className="mt-2 grid gap-4 lg:grid-cols-2">
        <div>
          <SectionTitle sub="Stated confidence vs observed frequency, all-time bins. Dot size = bin count; faint bars = counts; dashed diagonal = perfect calibration.">
            Reliability diagram
          </SectionTitle>
          <div className="card p-4">
            <ReliabilityDiagram bins={alltime?.bins ?? []} color={color} />
          </div>
        </div>
        <div>
          <SectionTitle sub="How much this agent moves its probability under cross-examination (propose → commit).">
            Persuadability
          </SectionTitle>
          {agentId === "house" ? (
            <EmptyState
              title="Not applicable to the House."
              hint="The house probability is a deterministic ensemble; it never debates, so it has no propose-to-commit delta."
            />
          ) : persuadability === null || persuadability.n === 0 ? (
            <EmptyState title="No propose/commit pairs recorded yet." />
          ) : (
            <div className="grid grid-cols-2 gap-3">
              <StatCard
                label="Avg. probability move"
                value={
                  persuadability.avg_move !== null
                    ? `${(persuadability.avg_move * 100).toFixed(1)} pts`
                    : "—"
                }
                sub="|p_final − p_initial|, mean"
              />
              <StatCard
                label="Moved under attack"
                value={`${persuadability.moved_count}/${persuadability.n}`}
                sub={`${((persuadability.moved_count / persuadability.n) * 100).toFixed(0)}% of debates`}
              />
            </div>
          )}
          <SectionTitle sub="Latest prompt versions for this agent (hash-identified, parent-linked).">
            Prompt version timeline
          </SectionTitle>
          {promptVersions.length === 0 ? (
            <EmptyState title="No prompt versions recorded." />
          ) : (
            <div className="card divide-y divide-ink-800">
              {promptVersions.slice(0, 6).map((pv, i) => (
                <div key={pv.id} className="flex items-center gap-3 px-4 py-2.5">
                  <span
                    className={`h-2 w-2 shrink-0 rounded-full ${i === 0 ? "" : "opacity-40"}`}
                    style={{ backgroundColor: color }}
                  />
                  <span className="font-mono text-xs text-ink-200">{pv.id}</span>
                  {i === 0 ? (
                    <span className="chip border-emerald-700/50 bg-emerald-900/20 text-emerald-400">
                      current
                    </span>
                  ) : null}
                  <span className="flex-1 truncate text-xs text-ink-400">
                    {pv.change_note ?? (pv.parent_id ? `evolved from ${pv.parent_id}` : "initial version")}
                  </span>
                  <span className="font-mono text-[10px] text-ink-400">
                    {fmtDate(pv.created_at)}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <div>
          <SectionTitle sub="Brier by sector (latest window per sector). Gray bars: n < 30 — insufficient data.">
            Brier by sector
          </SectionTitle>
          <div className="card p-4">
            <BrierBars data={windowsToBars(sectors, "sector:")} color={color} />
          </div>
        </div>
        <div>
          <SectionTitle sub="Brier by claim horizon in trading days. Gray bars: n < 30 — insufficient data.">
            Brier by horizon
          </SectionTitle>
          <div className="card p-4">
            <BrierBars data={windowsToBars(horizons, "horizon:")} color={color} />
          </div>
        </div>
      </div>

      <SectionTitle sub="Lowest Brier contributions — confident and right, or appropriately humble.">
        Best 5 calls
      </SectionTitle>
      <CallsTable calls={best} exp={exp} />

      <SectionTitle sub="Highest Brier contributions — confident and wrong.">
        Worst 5 calls
      </SectionTitle>
      <CallsTable calls={worst} exp={exp} />

      <SectionTitle sub="Post-mortems written by the reflection engine after resolutions; retrieved by similarity in future debates.">
        Reflections feed
      </SectionTitle>
      {reflections.length === 0 ? (
        <EmptyState title="No reflections yet for this agent." />
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          {reflections.map((r) => (
            <div key={r.id} className="card flex flex-col gap-2 p-4">
              <div className="flex flex-wrap items-center gap-2">
                <span
                  className={`chip ${
                    r.polarity === "mistake"
                      ? "border-rose-700/50 bg-rose-900/20 text-rose-400"
                      : "border-emerald-700/50 bg-emerald-900/20 text-emerald-400"
                  }`}
                >
                  {r.polarity}
                </span>
                <span className="font-mono text-xs font-semibold">{r.ticker}</span>
                <span className="font-mono text-[10px] text-ink-400">{fmtDate(r.as_of)}</span>
              </div>
              {r.setup_fingerprint ? (
                <div className="rounded-lg bg-ink-850 px-2.5 py-1.5 font-mono text-[11px] text-ink-300">
                  {r.setup_fingerprint}
                </div>
              ) : null}
              {r.diagnosis ? (
                <p className="text-xs leading-relaxed text-ink-300">
                  <span className="font-semibold text-ink-200">Diagnosis: </span>
                  {r.diagnosis}
                </p>
              ) : null}
              {r.lesson ? (
                <p className="text-xs leading-relaxed text-emerald-300">
                  <span className="font-semibold">Lesson: </span>
                  {r.lesson}
                </p>
              ) : null}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
