"""Postgres access: a thin pooled wrapper around psycopg3 (sync).

LLM calls are async; DB writes are cheap and synchronous — this avoids async-DB
complexity throughout the engine.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool


def _configure(conn: psycopg.Connection[Any]) -> None:
    try:
        from pgvector.psycopg import register_vector

        register_vector(conn)
    except psycopg.ProgrammingError:
        # vector extension not yet installed (pre-migration); fine for DDL work
        conn.rollback()


class Db:
    def __init__(self, dsn: str, *, pool_size: int = 5) -> None:
        self._pool = ConnectionPool(
            dsn,
            min_size=1,
            max_size=pool_size,
            kwargs={"row_factory": dict_row},
            configure=_configure,
            open=True,
        )

    @contextmanager
    def connection(self) -> Iterator[psycopg.Connection[Any]]:
        with self._pool.connection() as conn:
            yield conn

    @contextmanager
    def cursor(self) -> Iterator[psycopg.Cursor[Any]]:
        with self.connection() as conn, conn.cursor() as cur:
            yield cur

    def execute(self, sql: str, params: tuple | dict | None = None) -> None:
        with self.cursor() as cur:
            cur.execute(sql, params)

    def fetch_all(self, sql: str, params: tuple | dict | None = None) -> list[dict[str, Any]]:
        with self.cursor() as cur:
            cur.execute(sql, params)
            return list(cur.fetchall())

    def fetch_one(self, sql: str, params: tuple | dict | None = None) -> dict[str, Any] | None:
        with self.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchone()

    def close(self) -> None:
        self._pool.close()
