import Link from "next/link";
import { agentColor, agentName } from "@/lib/colors";
import { fmtProb } from "@/lib/format";

/** FR-SCORE-2: metrics with n < 30 render this badge instead of a number. */
export function InsufficientData({ n }: { n?: number }) {
  return (
    <span
      className="chip border-amber-700/50 bg-amber-900/20 text-amber-400"
      title={`Fewer than 30 resolved predictions${n !== undefined ? ` (n=${n})` : ""} — metric withheld (FR-SCORE-2).`}
    >
      insufficient data{n !== undefined ? ` (n=${n})` : ""}
    </span>
  );
}

export const MIN_N = 30;

export function AgentBadge({ id, size = "sm" }: { id: string; size?: "sm" | "lg" }) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 font-semibold ${size === "lg" ? "text-lg" : "text-sm"}`}
    >
      <span
        className={`inline-block rounded-full ${size === "lg" ? "h-3 w-3" : "h-2 w-2"}`}
        style={{ backgroundColor: agentColor(id) }}
      />
      {agentName(id)}
    </span>
  );
}

export function ProbBadge({
  p,
  direction,
}: {
  p: number | null;
  direction?: string;
}) {
  return (
    <span className="inline-flex items-center gap-1 rounded-lg border border-ink-600 bg-ink-800 px-2 py-0.5 font-mono text-sm font-semibold text-ink-100">
      {fmtProb(p)}
      {direction ? (
        <span className={direction === "above" ? "text-emerald-400" : "text-rose-400"}>
          {direction === "above" ? "↑" : "↓"}
        </span>
      ) : null}
    </span>
  );
}

export function EmptyState({ title, hint }: { title: string; hint?: string }) {
  return (
    <div className="card flex flex-col items-center gap-2 px-6 py-12 text-center">
      <div className="text-sm font-medium text-ink-300">{title}</div>
      {hint ? <div className="max-w-md text-xs text-ink-400">{hint}</div> : null}
    </div>
  );
}

export function StatCard({
  label,
  value,
  sub,
}: {
  label: string;
  value: React.ReactNode;
  sub?: React.ReactNode;
}) {
  return (
    <div className="card px-4 py-3">
      <div className="text-[11px] uppercase tracking-wider text-ink-400">{label}</div>
      <div className="mt-1 font-mono text-xl font-semibold">{value}</div>
      {sub ? <div className="mt-0.5 text-xs text-ink-400">{sub}</div> : null}
    </div>
  );
}

export function SectionTitle({
  children,
  sub,
}: {
  children: React.ReactNode;
  sub?: React.ReactNode;
}) {
  return (
    <div className="mb-3 mt-8 first:mt-0">
      <h2 className="text-base font-semibold text-ink-100">{children}</h2>
      {sub ? <p className="mt-0.5 text-xs text-ink-400">{sub}</p> : null}
    </div>
  );
}

export function StatusChip({ status }: { status: string }) {
  const styles: Record<string, string> = {
    complete: "border-emerald-700/50 bg-emerald-900/20 text-emerald-400",
    running: "border-sky-700/50 bg-sky-900/20 text-sky-400",
    failed: "border-rose-700/50 bg-rose-900/20 text-rose-400",
    aborted: "border-ink-600 bg-ink-800 text-ink-300",
  };
  return (
    <span className={`chip ${styles[status] ?? "border-ink-600 bg-ink-800 text-ink-300"}`}>
      {status}
    </span>
  );
}

export function OutcomePill({ outcome }: { outcome: string | null }) {
  if (outcome === "TRUE")
    return <span className="chip border-emerald-700/50 bg-emerald-900/20 text-emerald-400">TRUE</span>;
  if (outcome === "FALSE")
    return <span className="chip border-rose-700/50 bg-rose-900/20 text-rose-400">FALSE</span>;
  if (outcome === "VOID")
    return <span className="chip border-ink-600 bg-ink-800 text-ink-300">VOID</span>;
  return <span className="chip border-sky-700/50 bg-sky-900/20 text-sky-400">pending</span>;
}

export function DebateLink({
  debateId,
  exp,
  children,
}: {
  debateId: string;
  exp: string;
  children: React.ReactNode;
}) {
  return (
    <Link
      href={`/debates/${debateId}?exp=${encodeURIComponent(exp)}`}
      className="text-agent-technical underline-offset-2 hover:underline"
    >
      {children}
    </Link>
  );
}

export function Skeleton({ className = "" }: { className?: string }) {
  return <div className={`animate-pulse rounded-lg bg-ink-800 ${className}`} />;
}

export function PageSkeleton() {
  return (
    <div className="space-y-4">
      <Skeleton className="h-8 w-64" />
      <Skeleton className="h-40 w-full" />
      <Skeleton className="h-72 w-full" />
    </div>
  );
}
