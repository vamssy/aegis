import Link from "next/link";
import { notFound } from "next/navigation";
import { EmptyState, OutcomePill, ProbBadge, SectionTitle, StatusChip } from "@/components/ui";
import { getSession, listSessionDebates } from "@/lib/data/sessions";
import { resolveExperiment, withExp } from "@/lib/experiment";
import { fmtDate, fmtUsd } from "@/lib/format";

export const dynamic = "force-dynamic";

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export default async function SessionPage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const [{ id }, sp] = await Promise.all([params, searchParams]);
  const exp = resolveExperiment(sp);
  if (!UUID_RE.test(id)) notFound();

  const session = await getSession(id);
  if (!session) notFound();
  const debates = await listSessionDebates(id);

  return (
    <div className="mx-auto max-w-5xl">
      <div className="mb-1 text-xs text-ink-400">
        <Link href={withExp("/sessions", exp)} className="hover:underline">
          Sessions
        </Link>{" "}
        / {fmtDate(session.as_of)}
      </div>

      <div className="flex flex-wrap items-center gap-3">
        <h1 className="text-xl font-bold">Session {fmtDate(session.as_of)}</h1>
        <StatusChip status={session.status} />
        <span className="text-xs text-ink-400">
          {session.debate_count} debates · {session.prediction_count} predictions ·{" "}
          {fmtUsd(session.cost_usd)}
        </span>
      </div>

      <SectionTitle sub="Why these tickers: the screen ranks the universe by composite z-score across volume, news volume, 1-day move, and 52-week extremes (FR-DATA-7 receipts).">
        Shortlist receipts
      </SectionTitle>
      <div className="card overflow-x-auto">
        <table className="w-full min-w-[640px]">
          <thead className="border-b border-ink-700/60">
            <tr>
              <th className="table-th">Ticker</th>
              <th className="table-th">Composite z</th>
              <th className="table-th">Volume z</th>
              <th className="table-th">News volume z</th>
              <th className="table-th">|1d return| z</th>
              <th className="table-th">52w extreme z</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-ink-800">
            {session.shortlist.map((t) => (
              <tr key={t.ticker} className="hover:bg-ink-850">
                <td className="table-td font-mono font-semibold">{t.ticker}</td>
                <td className="table-td font-mono text-ink-100">
                  {t.composite_z?.toFixed(2) ?? "—"}
                </td>
                <td className="table-td font-mono text-ink-300">
                  {t.volume_z?.toFixed(2) ?? "—"}
                </td>
                <td className="table-td font-mono text-ink-300">
                  {t.news_volume_z?.toFixed(2) ?? "—"}
                </td>
                <td className="table-td font-mono text-ink-300">
                  {t.abs_return_1d_z?.toFixed(2) ?? "—"}
                </td>
                <td className="table-td font-mono text-ink-300">
                  {t.extreme_52w_z?.toFixed(2) ?? "—"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <SectionTitle sub="One debate per shortlisted ticker. Open a debate to read the full transcript.">
        Debates
      </SectionTitle>
      {debates.length === 0 ? (
        <EmptyState title="No debates recorded for this session." />
      ) : (
        <div className="grid gap-3 md:grid-cols-2">
          {debates.map((d) => {
            const resolved = d.true_count + d.false_count;
            return (
              <Link
                key={d.id}
                href={withExp(`/debates/${d.id}`, exp)}
                className="card flex flex-col gap-2 p-4 transition-colors hover:border-ink-600"
              >
                <div className="flex items-center justify-between">
                  <span className="font-mono text-lg font-bold">{d.ticker}</span>
                  <ProbBadge p={d.house_probability} />
                </div>
                <div className="flex flex-wrap items-center gap-2 text-xs text-ink-400">
                  <span>house probability</span>
                  <span>·</span>
                  <span>{d.prediction_count} predictions</span>
                  {resolved > 0 ? (
                    <>
                      <span>·</span>
                      <span className="inline-flex items-center gap-1">
                        <OutcomePill outcome="TRUE" /> ×{d.true_count}
                        <OutcomePill outcome="FALSE" /> ×{d.false_count}
                      </span>
                    </>
                  ) : (
                    <>
                      <span>·</span>
                      <span>unresolved</span>
                    </>
                  )}
                </div>
                <span className="text-xs text-agent-technical">
                  Read the debate →
                </span>
              </Link>
            );
          })}
        </div>
      )}
    </div>
  );
}
