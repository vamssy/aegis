-- 001_core.sql — Aegis core schema (PRD §11)
create extension if not exists vector;

create table experiments (
  id          text primary key,            -- 'live', 'replay-2026q1-blind', ...
  kind        text not null check (kind in ('live','replay')),
  config      jsonb not null,              -- universe, window, flags, seeds
  created_at  timestamptz not null default now()
);

create table agents (
  id          text primary key,            -- 'technical','fundamental','sentiment','house','critic'
  display_name text not null,
  created_at  timestamptz not null default now()
);

create table prompt_versions (
  id          text primary key,            -- sha256[:12]
  agent_id    text not null references agents(id),
  body        text not null,
  parent_id   text references prompt_versions(id),
  change_note text,
  created_at  timestamptz not null default now()
);

create table sessions (
  id          uuid primary key default gen_random_uuid(),
  experiment_id text not null references experiments(id),
  as_of       date not null,
  status      text not null check (status in ('running','complete','failed','aborted')),
  shortlist   jsonb not null,              -- tickers + screen scores (FR-DATA-7 receipts)
  cost_usd    numeric(8,4),
  started_at  timestamptz,
  finished_at timestamptz,
  unique (experiment_id, as_of)
);

create table debates (
  id          uuid primary key default gen_random_uuid(),
  session_id  uuid not null references sessions(id),
  ticker      text not null,
  state       jsonb not null,              -- full final graph state (transcript of record)
  unique (session_id, ticker)
);

create table debate_events (                -- realtime stream for the live viewer
  id          bigint generated always as identity primary key,
  debate_id   uuid not null references debates(id),
  seq         int not null,
  stage       text not null,               -- propose|rebut|revise|critique|synthesize
  agent_id    text references agents(id),
  payload     jsonb not null,
  created_at  timestamptz not null default now()
);
create index on debate_events (debate_id, seq);

create table predictions (                  -- APPEND-ONLY (no UPDATE/DELETE grants)
  id          uuid primary key default gen_random_uuid(),
  debate_id   uuid not null references debates(id),
  session_id  uuid not null references sessions(id),
  experiment_id text not null references experiments(id),
  agent_id    text not null references agents(id),
  prompt_version text not null references prompt_versions(id),
  ticker      text not null,
  claim_type  text not null check (claim_type in ('CLOSE_VS_REFERENCE','TOUCH_WITHIN_HORIZON')),
  direction   text not null check (direction in ('above','below')),
  threshold_pct numeric(6,3) not null,
  horizon_days int not null check (horizon_days in (3,5,10,21)),
  probability numeric(4,3) not null check (probability between 0.05 and 0.95),
  p_initial   numeric(4,3),                -- pre-rebuttal (FR-DEBATE-5)
  reference_close numeric(12,4) not null,
  as_of       date not null,
  resolve_on  date not null,               -- precomputed via trading calendar
  evidence    jsonb not null,
  reasoning_summary text not null,
  reflections_used uuid[] not null default '{}',
  weights_snapshot jsonb,                  -- house predictions only (FR-IMPROVE-4)
  fabrication_flag boolean not null default false,
  created_at  timestamptz not null default now()
);
create index on predictions (experiment_id, agent_id, resolve_on);
create index on predictions (ticker, as_of);

create table resolutions (                  -- APPEND-ONLY, 1:1 with predictions
  prediction_id uuid primary key references predictions(id),
  outcome     text not null check (outcome in ('TRUE','FALSE','VOID')),
  actual_value numeric(12,4),
  resolution_detail jsonb not null,
  resolved_at timestamptz not null default now()
);

create table critic_scores (
  id          uuid primary key default gen_random_uuid(),
  debate_id   uuid not null references debates(id),
  agent_id    text not null references agents(id),
  critic_model text not null,
  rubric      jsonb not null,              -- 5 dims + justifications
  composite   numeric(4,3) not null,
  created_at  timestamptz not null default now(),
  unique (debate_id, agent_id)
);

create table reflections (
  id          uuid primary key default gen_random_uuid(),
  agent_id    text not null references agents(id),
  prediction_id uuid not null references predictions(id),
  experiment_id text not null references experiments(id),
  polarity    text not null check (polarity in ('mistake','vindication')),
  body        jsonb not null,              -- the post-mortem object (§8.8)
  embedding   vector(1024),
  created_at  timestamptz not null default now()
);
create index on reflections using hnsw (embedding vector_cosine_ops);

create table agent_scores (                 -- materialized by the scoring engine
  experiment_id text not null references experiments(id),
  agent_id    text not null references agents(id),
  window_kind text not null,               -- 'rolling30','rolling60','alltime','sector:<x>','horizon:<n>','persuadability'
  as_of       date not null,
  n           int not null,
  brier       numeric(7,5),
  log_loss    numeric(8,5),
  ece         numeric(7,5),
  bins        jsonb,                       -- reliability diagram series
  vs_baseline_coin numeric(7,5),
  vs_baseline_baserate numeric(7,5),
  ci_low numeric(7,5),
  ci_high numeric(7,5),
  primary key (experiment_id, agent_id, window_kind, as_of)
);

create table runs (
  id uuid primary key default gen_random_uuid(),
  kind text not null,                       -- session|resolve|reflect|evolve|replay-day|score
  experiment_id text references experiments(id),
  status text not null,
  detail jsonb,
  tokens_in bigint,
  tokens_out bigint,
  cost_usd numeric(8,4),
  started_at timestamptz default now(),
  finished_at timestamptz
);

-- Seed reference rows
insert into agents (id, display_name) values
  ('technical', 'Graham'),
  ('fundamental', 'Buffett'),
  ('sentiment', 'Lynch'),
  ('house', 'Dalio'),
  ('critic', 'Critic');

insert into experiments (id, kind, config) values
  ('live', 'live', '{"universe": "sp20"}');
