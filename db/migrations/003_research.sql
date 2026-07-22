-- 003_research.sql — research artifacts: process-outcome stats, evolution A/B reports.

create table research_metrics (
  experiment_id text not null references experiments(id),
  metric        text not null,             -- 'process_outcome_spearman','reward_hacking_audit',...
  as_of         date not null,
  value         jsonb not null,            -- rho, ci, n, points, notes — shape per metric
  created_at    timestamptz not null default now(),
  primary key (experiment_id, metric, as_of)
);

create table evolution_reports (
  id            uuid primary key default gen_random_uuid(),
  agent_id      text not null references agents(id),
  old_version   text not null references prompt_versions(id),
  new_version   text not null references prompt_versions(id),
  control_experiment text not null references experiments(id),
  treatment_experiment text not null references experiments(id),
  brier_delta   numeric(7,5),              -- control - treatment (positive = improvement)
  ci_low        numeric(7,5),
  ci_high       numeric(7,5),
  n_control     int,
  n_treatment   int,
  verdict       text not null check (verdict in ('deployed','rejected','pending')),
  detail        jsonb,
  created_at    timestamptz not null default now()
);

do $$
begin
  grant select, insert, update, delete on research_metrics to aegis_app;
  grant select, insert, update on evolution_reports to aegis_app;
exception when others then
  raise notice 'skipping research grants (managed Postgres?): %', sqlerrm;
end
$$;
