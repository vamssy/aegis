import type { Metadata } from "next";
import { Suspense } from "react";
import "./globals.css";
import ExperimentSelector from "@/components/ExperimentSelector";
import SidebarNav from "@/components/SidebarNav";
import { listExperimentsSafe } from "@/lib/data/experiments";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "Aegis — Agents that keep score.",
  description:
    "A multi-agent trading research platform that measures whether language-model agents can reason, debate, and improve — with every prediction scored against reality.",
};

const DISCLAIMER =
  "Aegis is an AI-evaluation research project. It does not execute trades, manage assets, or provide investment, legal, or tax advice. All predictions are experimental outputs of language-model agents, are frequently wrong, and are published solely to measure and improve machine reasoning. Do not make financial decisions based on anything shown here.";

export default async function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const experiments = await listExperimentsSafe();

  return (
    <html lang="en">
      <body className="min-h-screen">
        <div className="flex min-h-screen">
          <aside className="sticky top-0 hidden h-screen w-56 shrink-0 flex-col border-r border-ink-700/60 bg-ink-900/60 md:flex">
            <div className="px-6 pb-2 pt-6">
              <div className="text-lg font-bold tracking-tight">
                <span className="text-agent-house">Aegis</span>
              </div>
              <div className="mt-1 text-[11px] leading-tight text-ink-400">
                Agents that keep score.
              </div>
            </div>
            <Suspense fallback={<div className="px-6 py-4 text-sm text-ink-400">…</div>}>
              <SidebarNav />
            </Suspense>
          </aside>

          <div className="flex min-w-0 flex-1 flex-col">
            <header className="sticky top-0 z-20 flex items-center justify-between gap-4 border-b border-ink-700/60 bg-ink-950/80 px-6 py-3 backdrop-blur">
              <h1 className="truncate text-sm font-semibold text-ink-200 md:text-base">
                Aegis — Agents that keep score.
              </h1>
              <Suspense fallback={null}>
                <ExperimentSelector
                  experiments={experiments.map((e) => ({ id: e.id, kind: e.kind }))}
                />
              </Suspense>
            </header>

            <main className="flex-1 px-6 py-6">{children}</main>

            <footer className="border-t border-ink-700/60 bg-ink-900/60 px-6 py-4">
              <p className="mx-auto max-w-4xl text-center text-[11px] leading-relaxed text-ink-400">
                {DISCLAIMER}
              </p>
            </footer>
          </div>
        </div>
      </body>
    </html>
  );
}
