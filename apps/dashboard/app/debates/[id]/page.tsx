import Link from "next/link";
import { notFound } from "next/navigation";
import DebateThread from "@/components/debate/DebateThread";
import { getDebateTranscript } from "@/lib/data/debates";
import { resolveExperiment, withExp } from "@/lib/experiment";
import { fmtDate } from "@/lib/format";

export const dynamic = "force-dynamic";

const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export default async function DebatePage({
  params,
  searchParams,
}: {
  params: Promise<{ id: string }>;
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const [{ id }, sp] = await Promise.all([params, searchParams]);
  const exp = resolveExperiment(sp);
  if (!UUID_RE.test(id)) notFound();

  const row = await getDebateTranscript(id);
  if (!row) notFound();
  const t = row.transcript;

  return (
    <div className="mx-auto max-w-5xl">
      <div className="mb-1 text-xs text-ink-400">
        <Link href={withExp("/sessions", exp)} className="hover:underline">
          Sessions
        </Link>{" "}
        /{" "}
        <Link href={withExp(`/sessions/${row.session_id}`, exp)} className="hover:underline">
          {fmtDate(row.as_of)}
        </Link>{" "}
        / {row.ticker}
      </div>

      <div className="mb-6 flex flex-wrap items-baseline gap-3">
        <h1 className="font-mono text-2xl font-bold">{row.ticker}</h1>
        <span className="text-sm text-ink-300">debate of {fmtDate(row.as_of)}</span>
        {t.referenceClose !== null ? (
          <span className="text-xs text-ink-400">
            reference close{" "}
            <span className="font-mono text-ink-200">{t.referenceClose.toFixed(2)}</span>
          </span>
        ) : null}
      </div>

      <DebateThread transcript={t} />
    </div>
  );
}
