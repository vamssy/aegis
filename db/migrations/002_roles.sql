-- 002_roles.sql — append-only enforcement + RLS-ready roles.
-- Wrapped in one tolerant block so the SAME file runs on:
--   * vanilla Docker postgres (roles created, grants applied — enforces FR-LEDGER-1)
--   * managed Postgres (Neon/Supabase) where role creation may be restricted or
--     rejected (weak-password policy) — the block is skipped gracefully and the
--     dashboard reads as the owner (a read-only viewer needs no separate role).
do $$
begin
  if not exists (select from pg_roles where rolname = 'aegis_app') then
    create role aegis_app login password 'Aegis_App_9x7Kq2v';
  end if;
  if not exists (select from pg_roles where rolname = 'anon') then
    create role anon nologin;
  end if;

  grant usage on schema public to aegis_app;
  grant usage on schema public to anon;

  -- Application role: INSERT+SELECT only on the append-only ledger (FR-LEDGER-1).
  grant select, insert on predictions, resolutions to aegis_app;
  grant select, insert, update on sessions, runs, experiments to aegis_app;
  -- debates.state is written 'running' up-front (so debate_events can stream
  -- against the FK during the live viewer) and finalized once at persist time.
  grant select, insert, update on debates to aegis_app;
  grant select, insert on debate_events, critic_scores, reflections,
    prompt_versions, agents to aegis_app;
  grant select, insert, update, delete on agent_scores to aegis_app;  -- rebuildable
  grant usage, select on all sequences in schema public to aegis_app;

  -- Explicitly revoke mutation on the ledger from every non-superuser role.
  revoke update, delete on predictions, resolutions from aegis_app, anon;

  -- anon: read-only; presentation views are granted in views.sql.
  grant select on agents, experiments, prompt_versions to anon;
exception when others then
  raise notice 'skipping app-role/grant setup (managed Postgres?): %', sqlerrm;
end
$$;
