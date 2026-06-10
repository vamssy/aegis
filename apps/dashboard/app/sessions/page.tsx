import Link from "next/link";
import { EmptyState, SectionTitle, StatusChip } from "@/components/ui";
import { listSessions } from "@/lib/data/sessions";
import { resolveExperiment, withExp } from "@/lib/experiment";
import { fmtDate, fmtUsd } from "@/lib/format";

export const dynamic = "force-dynamic";

export default async function SessionsPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const exp = resolveExperiment(await searchParams);
  const sessions = await listSessions(exp);

  return (
    <div className="mx-auto max-w-5xl">
      <SectionTitle sub={`One session per trading day · experiment ${exp}`}>
        Sessions
      </SectionTitle>

      {sessions.length === 0 ? (
        <EmptyState
          title="No sessions in this experiment yet."
          hint="Sessions appear after the engine runs a daily debate cycle (live) or a replay day."
        />
      ) : (
        <div className="flex flex-col gap-2">
          {sessions.map((s) => (
            <Link
              key={s.id}
              href={withExp(`/sessions/${s.id}`, exp)}
              className="card flex flex-col gap-2 px-4 py-3 transition-colors hover:border-ink-600"
            >
              <div className="flex flex-wrap items-center gap-3">
                <span className="font-mono text-sm font-semibold text-ink-100">
                  {fmtDate(s.as_of)}
                </span>
                <StatusChip status={s.status} />
                <span className="text-xs text-ink-400">
                  {s.debate_count} debates · {s.prediction_count} predictions ·{" "}
                  {fmtUsd(s.cost_usd)}
                </span>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {s.shortlist.map((t) => (
                  <span
                    key={t.ticker}
                    className="chip border-ink-600 bg-ink-800 text-ink-200"
                    title={
                      t.composite_z !== null
                        ? `screen score (composite z): ${t.composite_z.toFixed(2)}`
                        : undefined
                    }
                  >
                    {t.ticker}
                    {t.composite_z !== null ? (
                      <span className="font-mono text-[10px] text-ink-400">
                        z={t.composite_z.toFixed(1)}
                      </span>
                    ) : null}
                  </span>
                ))}
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
