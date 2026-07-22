-- views.sql — presentation views (the dashboard contract; re-runnable).
-- Rule: PostgREST-compatible — flat selects, column filters, ordering only.
-- All statistics are materialized by the scoring engine; views only join/filter.
-- Per-row arithmetic (a single squared error) is the only math allowed here.

create or replace view v_experiments as
select id, kind, config, created_at
from experiments;

create or replace view v_scoreboard as
select
  s.experiment_id,
  s.agent_id,
  a.display_name,
  s.as_of,
  s.n,
  s.brier,
  s.log_loss,
  s.ece,
  s.vs_baseline_coin,
  s.vs_baseline_baserate,
  s.ci_low,
  s.ci_high,
  spark.spark
from agent_scores s
join agents a on a.id = s.agent_id
cross join lateral (
  select jsonb_agg(jsonb_build_object('as_of', b.as_of, 'brier', b.brier) order by b.as_of) as spark
  from (
    select brier, as_of
    from agent_scores b
    where b.experiment_id = s.experiment_id
      and b.agent_id = s.agent_id
      and b.window_kind = 'rolling30'
    order by as_of desc
    limit 15
  ) b
) spark
where s.window_kind = 'rolling30'
  and s.as_of = (
    select max(m.as_of) from agent_scores m
    where m.experiment_id = s.experiment_id
      and m.agent_id = s.agent_id
      and m.window_kind = 'rolling30'
  );

create or replace view v_improvement_series as
select experiment_id, agent_id, as_of, n, brier, ci_low, ci_high,
       vs_baseline_coin, vs_baseline_baserate
from agent_scores
where window_kind = 'rolling30';

create or replace view v_agent_windows as
select experiment_id, agent_id, window_kind, as_of, n, brier, log_loss, ece, bins,
       vs_baseline_coin, vs_baseline_baserate, ci_low, ci_high
from agent_scores;

create or replace view v_sessions as
select
  s.id,
  s.experiment_id,
  s.as_of,
  s.status,
  s.shortlist,
  s.cost_usd,
  s.started_at,
  s.finished_at,
  (select count(*) from debates d where d.session_id = s.id) as debate_count,
  (select count(*) from predictions p where p.session_id = s.id) as prediction_count
from sessions s;

create or replace view v_session_debates as
select
  d.id,
  d.session_id,
  s.experiment_id,
  s.as_of,
  d.ticker,
  (select count(*) from predictions p where p.debate_id = d.id) as prediction_count,
  (select count(*) from predictions p
     join resolutions r on r.prediction_id = p.id
     where p.debate_id = d.id and r.outcome = 'TRUE') as true_count,
  (select count(*) from predictions p
     join resolutions r on r.prediction_id = p.id
     where p.debate_id = d.id and r.outcome = 'FALSE') as false_count,
  (select p.probability from predictions p
     where p.debate_id = d.id and p.agent_id = 'house' limit 1) as house_probability
from debates d
join sessions s on s.id = d.session_id;

create or replace view v_debate_transcript as
select
  d.id,
  d.session_id,
  s.experiment_id,
  s.as_of,
  d.ticker,
  d.state,
  (select jsonb_agg(jsonb_build_object(
      'agent_id', c.agent_id, 'rubric', c.rubric,
      'composite', c.composite, 'critic_model', c.critic_model))
   from critic_scores c where c.debate_id = d.id) as critic_scores,
  (select jsonb_agg(jsonb_build_object(
      'id', p.id, 'agent_id', p.agent_id, 'claim_type', p.claim_type,
      'direction', p.direction, 'threshold_pct', p.threshold_pct,
      'horizon_days', p.horizon_days, 'probability', p.probability,
      'p_initial', p.p_initial, 'reference_close', p.reference_close,
      'resolve_on', p.resolve_on, 'evidence', p.evidence,
      'reasoning_summary', p.reasoning_summary,
      'fabrication_flag', p.fabrication_flag,
      'prompt_version', p.prompt_version,
      'weights_snapshot', p.weights_snapshot,
      'outcome', r.outcome, 'actual_value', r.actual_value,
      'resolution_detail', r.resolution_detail, 'resolved_at', r.resolved_at))
   from predictions p
   left join resolutions r on r.prediction_id = p.id
   where p.debate_id = d.id) as predictions
from debates d
join sessions s on s.id = d.session_id;

create or replace view v_agent_calls as
select
  p.id,
  p.experiment_id,
  p.agent_id,
  p.ticker,
  p.as_of,
  p.claim_type,
  p.direction,
  p.threshold_pct,
  p.horizon_days,
  p.probability,
  p.p_initial,
  p.debate_id,
  r.outcome,
  r.actual_value,
  r.resolved_at,
  case
    when r.outcome = 'TRUE'  then power(p.probability - 1, 2)
    when r.outcome = 'FALSE' then power(p.probability, 2)
  end as brier_contribution
from predictions p
join resolutions r on r.prediction_id = p.id
where r.outcome in ('TRUE', 'FALSE');

create or replace view v_persuadability as
select
  p.experiment_id,
  p.agent_id,
  count(*) filter (where p.p_initial is not null) as n,
  avg(abs(p.probability - p.p_initial)) filter (where p.p_initial is not null) as avg_move,
  count(*) filter (where p.p_initial is not null and p.probability <> p.p_initial) as moved_count
from predictions p
where p.agent_id <> 'house'
group by p.experiment_id, p.agent_id;

create or replace view v_process_outcome_points as
select
  c.debate_id,
  s.experiment_id,
  c.agent_id,
  c.composite as critic_composite,
  v.brier_contribution,
  v.ticker,
  v.as_of
from critic_scores c
join debates d on d.id = c.debate_id
join sessions s on s.id = d.session_id
join v_agent_calls v on v.debate_id = c.debate_id and v.agent_id = c.agent_id;

create or replace view v_research_metrics as
select experiment_id, metric, as_of, value, created_at
from research_metrics;

create or replace view v_prompt_versions as
select pv.id, pv.agent_id, pv.body, pv.parent_id, pv.change_note, pv.created_at
from prompt_versions pv;

create or replace view v_reflections_feed as
select
  rf.id,
  rf.agent_id,
  rf.experiment_id,
  rf.prediction_id,
  rf.polarity,
  rf.body,
  rf.created_at,
  p.ticker,
  p.as_of
from reflections rf
join predictions p on p.id = rf.prediction_id;

create or replace view v_evolution_reports as
select id, agent_id, old_version, new_version, control_experiment,
       treatment_experiment, brier_delta, ci_low, ci_high, n_control,
       n_treatment, verdict, detail, created_at
from evolution_reports;

create or replace view v_debate_events as
select id, debate_id, seq, stage, agent_id, payload, created_at
from debate_events;

create or replace view v_runs_recent as
select id, kind, experiment_id, status, detail, tokens_in, tokens_out,
       cost_usd, started_at, finished_at
from runs;

-- Read-only public access (Supabase anon role; skipped where anon is absent)
do $$
begin
  grant select on
    v_experiments, v_scoreboard, v_improvement_series, v_agent_windows,
    v_sessions, v_session_debates, v_debate_transcript, v_agent_calls,
    v_persuadability, v_process_outcome_points, v_research_metrics,
    v_prompt_versions, v_reflections_feed, v_evolution_reports,
    v_debate_events, v_runs_recent
  to anon;
exception when others then
  raise notice 'skipping anon view grants (managed Postgres?): %', sqlerrm;
end
$$;
