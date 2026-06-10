-- 002_roles.sql — append-only enforcement + RLS-ready roles.
-- Guarded so the same file runs on vanilla Docker postgres AND on Supabase
-- (where anon/service_role pre-exist and some statements are restricted).

do $$
begin
  if not exists (select from pg_roles where rolname = 'aegis_app') then
    create role aegis_app login password 'aegis_app';
  end if;
  if not exists (select from pg_roles where rolname = 'anon') then
    create role anon nologin;
  end if;
end
$$;

grant usage on schema public to aegis_app;
grant usage on schema public to anon;

-- Application role: INSERT+SELECT only on the append-only ledger (FR-LEDGER-1).
grant select, insert on predictions, resolutions to aegis_app;
grant select, insert, update on sessions, runs, experiments to aegis_app;
-- debates.state is written as 'running' up-front (so debate_events can stream
-- against the FK during the live viewer) and finalized once at persist time.
grant select, insert, update on debates to aegis_app;
grant select, insert on debate_events, critic_scores, reflections,
  prompt_versions, agents to aegis_app;
grant select, insert, update, delete on agent_scores to aegis_app;  -- materialized, rebuildable
grant usage, select on all sequences in schema public to aegis_app;

-- Explicitly revoke mutation on the ledger from every non-superuser role.
revoke update, delete on predictions, resolutions from aegis_app, anon;

-- anon: read-only; presentation views are granted in views.sql.
grant select on agents, experiments, prompt_versions to anon;
