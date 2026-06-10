import "server-only";
import { int, num, sql } from "@/lib/db";

export interface EvolutionReportRow {
  id: string;
  agent_id: string;
  old_version: string;
  new_version: string;
  control_experiment: string;
  treatment_experiment: string;
  brier_delta: number | null;
  ci_low: number | null;
  ci_high: number | null;
  n_control: number;
  n_treatment: number;
  verdict: "deployed" | "rejected" | "pending" | string;
  created_at: string;
}

export async function listEvolutionReports(limit = 50): Promise<EvolutionReportRow[]> {
  const rows = await sql()`
    select id, agent_id, old_version, new_version, control_experiment,
           treatment_experiment, brier_delta, ci_low, ci_high,
           n_control, n_treatment, verdict, created_at
    from v_evolution_reports
    order by created_at desc
    limit ${limit}
  `;
  return rows.map((r) => ({
    id: String(r.id),
    agent_id: String(r.agent_id),
    old_version: String(r.old_version),
    new_version: String(r.new_version),
    control_experiment: String(r.control_experiment),
    treatment_experiment: String(r.treatment_experiment),
    brier_delta: num(r.brier_delta),
    ci_low: num(r.ci_low),
    ci_high: num(r.ci_high),
    n_control: int(r.n_control),
    n_treatment: int(r.n_treatment),
    verdict: String(r.verdict),
    created_at: String(r.created_at),
  }));
}

export interface PromptVersionListRow {
  id: string;
  agent_id: string;
  parent_id: string | null;
  change_note: string | null;
  created_at: string;
}

export async function listAllPromptVersions(limit = 100): Promise<PromptVersionListRow[]> {
  const rows = await sql()`
    select id, agent_id, parent_id, change_note, created_at
    from v_prompt_versions
    order by created_at desc
    limit ${limit}
  `;
  return rows.map((r) => ({
    id: String(r.id),
    agent_id: String(r.agent_id),
    parent_id: r.parent_id ? String(r.parent_id) : null,
    change_note: r.change_note ? String(r.change_note) : null,
    created_at: String(r.created_at),
  }));
}
