import LiveViewer, { type LiveSessionOption } from "@/components/live/LiveViewer";
import { SectionTitle } from "@/components/ui";
import {
  getLatestSession,
  listRunningSessions,
  listSessionDebates,
  type SessionRow,
} from "@/lib/data/sessions";
import { resolveExperiment } from "@/lib/experiment";
import { fmtDate } from "@/lib/format";

export const dynamic = "force-dynamic";

async function toOption(s: SessionRow): Promise<LiveSessionOption> {
  const debates = await listSessionDebates(s.id);
  return {
    id: s.id,
    as_of: fmtDate(s.as_of),
    status: s.status,
    debates: debates.map((d) => ({ id: d.id, ticker: d.ticker })),
  };
}

export default async function LivePage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const exp = resolveExperiment(await searchParams);

  const running = await listRunningSessions(exp);
  const runningOptions = await Promise.all(running.map(toOption));
  const latest = running.length === 0 ? await getLatestSession(exp) : null;
  const latestOption = latest ? await toOption(latest) : null;

  return (
    <div className="mx-auto max-w-5xl">
      <SectionTitle sub="Agent turns stream to this page while a session runs (poll provider now, Supabase Realtime later — same subscribe contract).">
        Live debate viewer
      </SectionTitle>
      <LiveViewer runningSessions={runningOptions} latestSession={latestOption} />
    </div>
  );
}
