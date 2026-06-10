import Link from "next/link";
import { AgentBadge, SectionTitle } from "@/components/ui";
import { AGENT_IDS } from "@/lib/colors";
import { resolveExperiment, withExp } from "@/lib/experiment";

export const dynamic = "force-dynamic";

export default async function AgentsIndexPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const exp = resolveExperiment(await searchParams);
  return (
    <div className="mx-auto max-w-4xl">
      <SectionTitle sub="Three specialist analysts and the calibration-weighted house ensemble.">
        Agents
      </SectionTitle>
      <div className="grid gap-3 sm:grid-cols-2">
        {AGENT_IDS.map((id) => (
          <Link
            key={id}
            href={withExp(`/agents/${id}`, exp)}
            className="card flex items-center justify-between p-4 transition-colors hover:border-ink-600"
          >
            <AgentBadge id={id} size="lg" />
            <span className="text-xs text-agent-technical">profile →</span>
          </Link>
        ))}
      </div>
    </div>
  );
}
