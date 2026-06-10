"""Tiny SQL migration runner: numbered files + a schema_migrations table, then
re-applies the (idempotent) presentation views. Plain SQL keeps the schema
portable to Supabase unchanged."""

from __future__ import annotations

from pathlib import Path

import psycopg


def apply_migrations(dsn: str, db_dir: Path) -> list[str]:
    """Apply pending db/migrations/*.sql in name order; re-run views.sql. Returns
    the list of applied migration names."""
    migrations_dir = db_dir / "migrations"
    applied: list[str] = []
    with psycopg.connect(dsn, autocommit=False) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                create table if not exists schema_migrations (
                  name text primary key,
                  applied_at timestamptz not null default now()
                )
                """
            )
            conn.commit()
            cur.execute("select name from schema_migrations")
            done = {row[0] for row in cur.fetchall()}
            for path in sorted(migrations_dir.glob("*.sql")):
                if path.name in done:
                    continue
                cur.execute(path.read_text())
                cur.execute(
                    "insert into schema_migrations (name) values (%s)", (path.name,)
                )
                conn.commit()
                applied.append(path.name)
            views = db_dir / "views.sql"
            if views.exists():
                cur.execute(views.read_text())
                conn.commit()
    return applied
