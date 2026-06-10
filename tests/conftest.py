"""Shared fixtures. DB tests need a running postgres (docker compose up -d db)."""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from pathlib import Path

import psycopg
import pytest

from aegis.ledger.db import Db
from aegis.ledger.migrate import apply_migrations
from aegis.ledger.repos import Repos

REPO_ROOT = Path(__file__).resolve().parents[1]
DSN = os.environ.get("DATABASE_URL", "postgresql://aegis:aegis@localhost:5434/aegis")


def _db_available() -> bool:
    try:
        with psycopg.connect(DSN, connect_timeout=2):
            return True
    except psycopg.OperationalError:
        return False


_DB_UP = _db_available()

requires_db = pytest.mark.skipif(not _DB_UP, reason="postgres not reachable")


@pytest.fixture(scope="session")
def dsn() -> str:
    if not _DB_UP:
        pytest.skip("postgres not reachable")
    apply_migrations(DSN, REPO_ROOT / "db")
    return DSN


@pytest.fixture(scope="session")
def db(dsn: str) -> Iterator[Db]:
    instance = Db(dsn)
    yield instance
    instance.close()


@pytest.fixture(scope="session")
def repos(db: Db) -> Repos:
    return Repos(db)


@pytest.fixture()
def experiment_id(repos: Repos) -> Iterator[str]:
    """A throwaway experiment namespace, cleaned up after the test."""
    exp_id = f"test-{uuid.uuid4().hex[:8]}"
    repos.experiments.create(exp_id, "replay", {"test": True})
    yield exp_id
    repos.experiments.delete_namespace(exp_id)
