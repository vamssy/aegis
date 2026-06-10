"use client";

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { DEFAULT_EXPERIMENT } from "@/lib/experiment";

export interface ExperimentOption {
  id: string;
  kind: string;
}

/**
 * Dropdown populated from v_experiments (passed as props from the server
 * layout). Changing it rewrites ?exp= on the current path; nav links
 * preserve the param (see SidebarNav).
 */
export default function ExperimentSelector({
  experiments,
}: {
  experiments: ExperimentOption[];
}) {
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const current = searchParams.get("exp") ?? DEFAULT_EXPERIMENT;

  const options =
    experiments.length > 0 ? experiments : [{ id: current, kind: "replay" }];

  return (
    <label className="flex items-center gap-2 text-xs text-ink-300">
      <span className="hidden sm:inline uppercase tracking-wider">Experiment</span>
      <select
        value={current}
        onChange={(e) => {
          const params = new URLSearchParams(searchParams.toString());
          params.set("exp", e.target.value);
          router.push(`${pathname}?${params.toString()}`);
        }}
        className="rounded-lg border border-ink-600 bg-ink-800 px-2.5 py-1.5 text-sm text-ink-100 outline-none focus:border-agent-technical"
      >
        {options.map((exp) => (
          <option key={exp.id} value={exp.id}>
            {exp.id} ({exp.kind})
          </option>
        ))}
      </select>
    </label>
  );
}
