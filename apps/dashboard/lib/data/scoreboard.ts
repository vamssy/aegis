import "server-only";
import { num, int, sql } from "@/lib/db";

export interface SparkPoint {
  as_of: string;
  brier: number;
}

export interface ScoreboardRow {
  agent_id: string;
  display_name: string;
  as_of: string;
  n: number;
  brier: number | null;
  log_loss: number | null;
  ece: number | null;
  vs_baseline_coin: number | null;
  vs_baseline_baserate: number | null;
  ci_low: number | null;
  ci_high: number | null;
  spark: SparkPoint[];
}

export async function getScoreboard(experimentId: string): Promise<ScoreboardRow[]> {
  const rows = await sql()`
    select agent_id, display_name, as_of, n, brier, log_loss, ece,
           vs_baseline_coin, vs_baseline_baserate, ci_low, ci_high, spark
    from v_scoreboard
    where experiment_id = ${experimentId}
    order by brier asc nulls last
  `;
  return rows.map((r) => ({
    agent_id: String(r.agent_id),
    display_name: String(r.display_name),
    as_of: String(r.as_of),
    n: int(r.n),
    brier: num(r.brier),
    log_loss: num(r.log_loss),
    ece: num(r.ece),
    vs_baseline_coin: num(r.vs_baseline_coin),
    vs_baseline_baserate: num(r.vs_baseline_baserate),
    ci_low: num(r.ci_low),
    ci_high: num(r.ci_high),
    spark: Array.isArray(r.spark)
      ? r.spark.map((p: { as_of: string; brier: unknown }) => ({
          as_of: String(p.as_of),
          brier: Number(p.brier),
        }))
      : [],
  }));
}

export interface ImprovementPoint {
  agent_id: string;
  as_of: string;
  n: number;
  brier: number | null;
  ci_low: number | null;
  ci_high: number | null;
  vs_baseline_coin: number | null;
  vs_baseline_baserate: number | null;
}

export async function getImprovementSeries(
  experimentId: string
): Promise<ImprovementPoint[]> {
  const rows = await sql()`
    select agent_id, as_of, n, brier, ci_low, ci_high,
           vs_baseline_coin, vs_baseline_baserate
    from v_improvement_series
    where experiment_id = ${experimentId}
    order by as_of asc
  `;
  return rows.map((r) => ({
    agent_id: String(r.agent_id),
    as_of: String(r.as_of),
    n: int(r.n),
    brier: num(r.brier),
    ci_low: num(r.ci_low),
    ci_high: num(r.ci_high),
    vs_baseline_coin: num(r.vs_baseline_coin),
    vs_baseline_baserate: num(r.vs_baseline_baserate),
  }));
}
