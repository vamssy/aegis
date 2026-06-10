"""Repositories over the append-only ledger. No update methods exist for
predictions/resolutions — one of three layers enforcing FR-PRED-5 (the others:
DB grants in 002_roles.sql and the adversarial test)."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

from psycopg.types.json import Jsonb

from aegis.core.types import Outcome
from aegis.ledger.db import Db
from aegis.ledger.models import (
    AgentScoreRow,
    PredictionRecord,
    ResolutionRecord,
    ResolvedPair,
)


def _f(v: Any) -> float | None:
    return float(v) if v is not None else None


class ExperimentRepo:
    def __init__(self, db: Db) -> None:
        self._db = db

    def create(self, experiment_id: str, kind: str, config: dict[str, Any]) -> None:
        self._db.execute(
            "insert into experiments (id, kind, config) values (%s, %s, %s)",
            (experiment_id, kind, Jsonb(config)),
        )

    def exists(self, experiment_id: str) -> bool:
        return (
            self._db.fetch_one("select 1 from experiments where id = %s", (experiment_id,))
            is not None
        )

    def get_config(self, experiment_id: str) -> dict[str, Any] | None:
        row = self._db.fetch_one("select config from experiments where id = %s", (experiment_id,))
        return row["config"] if row else None

    def update_config(self, experiment_id: str, config: dict[str, Any]) -> None:
        self._db.execute(
            "update experiments set config = %s where id = %s",
            (Jsonb(config), experiment_id),
        )

    def delete_namespace(self, experiment_id: str) -> None:
        """Dev/seed convenience: wipe one experiment's rows (never 'live' data in prod)."""
        if experiment_id == "live":
            raise ValueError("refusing to delete the live experiment")
        for sql in [
            "delete from reflections where experiment_id = %s",
            "delete from resolutions where prediction_id in (select id from predictions where experiment_id = %s)",
            "delete from research_metrics where experiment_id = %s",
            "delete from predictions where experiment_id = %s",
            "delete from critic_scores where debate_id in (select d.id from debates d join sessions s on s.id = d.session_id where s.experiment_id = %s)",
            "delete from debate_events where debate_id in (select d.id from debates d join sessions s on s.id = d.session_id where s.experiment_id = %s)",
            "delete from debates where session_id in (select id from sessions where experiment_id = %s)",
            "delete from agent_scores where experiment_id = %s",
            "delete from sessions where experiment_id = %s",
            "delete from runs where experiment_id = %s",
            "delete from experiments where id = %s",
        ]:
            self._db.execute(sql, (experiment_id,))


class SessionRepo:
    def __init__(self, db: Db) -> None:
        self._db = db

    def insert(self, experiment_id: str, as_of: date, shortlist: list[dict[str, Any]]) -> UUID:
        row = self._db.fetch_one(
            """
            insert into sessions (experiment_id, as_of, status, shortlist, started_at)
            values (%s, %s, 'running', %s, now())
            returning id
            """,
            (experiment_id, as_of, Jsonb(shortlist)),
        )
        assert row is not None
        return row["id"]

    def finish(self, session_id: UUID, status: str, cost_usd: float) -> None:
        self._db.execute(
            "update sessions set status = %s, cost_usd = %s, finished_at = now() where id = %s",
            (status, cost_usd, session_id),
        )

    def exists(self, experiment_id: str, as_of: date) -> bool:
        return (
            self._db.fetch_one(
                "select 1 from sessions where experiment_id = %s and as_of = %s",
                (experiment_id, as_of),
            )
            is not None
        )


class DebateRepo:
    def __init__(self, db: Db) -> None:
        self._db = db

    def insert(self, session_id: UUID, ticker: str, state: dict[str, Any]) -> UUID:
        row = self._db.fetch_one(
            "insert into debates (session_id, ticker, state) values (%s, %s, %s) returning id",
            (session_id, ticker, Jsonb(state)),
        )
        assert row is not None
        return row["id"]

    def update_state(self, debate_id: UUID, state: dict[str, Any]) -> None:
        """The transcript-of-record is finalized exactly once at persist time;
        the row is created up-front so debate_events can stream against the FK."""
        self._db.execute("update debates set state = %s where id = %s", (Jsonb(state), debate_id))


class DebateEventRepo:
    def __init__(self, db: Db) -> None:
        self._db = db

    def insert(
        self,
        debate_id: UUID,
        seq: int,
        stage: str,
        agent_id: str | None,
        payload: dict[str, Any],
    ) -> None:
        self._db.execute(
            """
            insert into debate_events (debate_id, seq, stage, agent_id, payload)
            values (%s, %s, %s, %s, %s)
            """,
            (debate_id, seq, stage, agent_id, Jsonb(payload)),
        )


class PromptVersionRepo:
    def __init__(self, db: Db) -> None:
        self._db = db

    @staticmethod
    def version_id(body: str) -> str:
        return hashlib.sha256(body.encode()).hexdigest()[:12]

    def ensure(
        self,
        agent_id: str,
        body: str,
        parent_id: str | None = None,
        change_note: str | None = None,
    ) -> str:
        vid = self.version_id(body)
        self._db.execute(
            """
            insert into prompt_versions (id, agent_id, body, parent_id, change_note)
            values (%s, %s, %s, %s, %s)
            on conflict (id) do nothing
            """,
            (vid, agent_id, body, parent_id, change_note),
        )
        return vid

    def get_body(self, version_id: str) -> str | None:
        row = self._db.fetch_one("select body from prompt_versions where id = %s", (version_id,))
        return row["body"] if row else None

    def history(self, agent_id: str) -> list[dict[str, Any]]:
        return self._db.fetch_all(
            "select id, parent_id, change_note, created_at from prompt_versions "
            "where agent_id = %s order by created_at",
            (agent_id,),
        )


class PredictionRepo:
    def __init__(self, db: Db) -> None:
        self._db = db

    def insert(self, p: PredictionRecord) -> UUID:
        row = self._db.fetch_one(
            """
            insert into predictions (
              debate_id, session_id, experiment_id, agent_id, prompt_version,
              ticker, claim_type, direction, threshold_pct, horizon_days,
              probability, p_initial, reference_close, as_of, resolve_on,
              evidence, reasoning_summary, reflections_used, weights_snapshot,
              fabrication_flag
            ) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            returning id
            """,
            (
                p.debate_id,
                p.session_id,
                p.experiment_id,
                p.agent_id,
                p.prompt_version,
                p.ticker,
                p.claim_type,
                p.direction,
                p.threshold_pct,
                p.horizon_days,
                p.probability,
                p.p_initial,
                p.reference_close,
                p.as_of,
                p.resolve_on,
                Jsonb(p.evidence),
                p.reasoning_summary,
                p.reflections_used,
                Jsonb(p.weights_snapshot) if p.weights_snapshot is not None else None,
                p.fabrication_flag,
            ),
        )
        assert row is not None
        return row["id"]

    def due_for_resolution(self, experiment_id: str, on_or_before: date) -> list[dict[str, Any]]:
        """Unresolved predictions whose resolve_on has passed."""
        return self._db.fetch_all(
            """
            select p.* from predictions p
            left join resolutions r on r.prediction_id = p.id
            where p.experiment_id = %s and p.resolve_on <= %s and r.prediction_id is null
            order by p.resolve_on, p.created_at
            """,
            (experiment_id, on_or_before),
        )

    def resolved_pairs(
        self,
        experiment_id: str,
        agent_id: str | None = None,
        include_void: bool = False,
    ) -> list[ResolvedPair]:
        """All resolved predictions in resolution order (the scoring engine's input)."""
        sql = """
            select p.id, p.agent_id, p.ticker, p.as_of, p.probability,
                   p.claim_type, p.direction, p.threshold_pct, p.horizon_days,
                   r.outcome, r.resolved_at
            from predictions p
            join resolutions r on r.prediction_id = p.id
            where p.experiment_id = %s
        """
        params: list[Any] = [experiment_id]
        if agent_id is not None:
            sql += " and p.agent_id = %s"
            params.append(agent_id)
        if not include_void:
            sql += " and r.outcome in ('TRUE','FALSE')"
        sql += " order by r.resolved_at, p.resolve_on, p.created_at"
        rows = self._db.fetch_all(sql, tuple(params))
        return [
            ResolvedPair(
                prediction_id=row["id"],
                agent_id=row["agent_id"],
                ticker=row["ticker"],
                as_of=row["as_of"],
                probability=float(row["probability"]),
                outcome=Outcome(row["outcome"]),
                resolved_at=row["resolved_at"],
                claim_type=row["claim_type"],
                direction=row["direction"],
                threshold_pct=float(row["threshold_pct"]),
                horizon_days=row["horizon_days"],
            )
            for row in rows
        ]

    def claims_in_experiment(self, experiment_id: str) -> list[dict[str, Any]]:
        """Distinct claim specs used (for base-rate table computation)."""
        return self._db.fetch_all(
            """
            select distinct claim_type, direction, threshold_pct, horizon_days
            from predictions where experiment_id = %s
            """,
            (experiment_id,),
        )


class ResolutionRepo:
    def __init__(self, db: Db) -> None:
        self._db = db

    def insert(self, r: ResolutionRecord) -> bool:
        """Idempotent (FR-RESOLVE-2): returns False when already resolved."""
        with self._db.cursor() as cur:
            cur.execute(
                """
                insert into resolutions (prediction_id, outcome, actual_value, resolution_detail)
                values (%s, %s, %s, %s)
                on conflict (prediction_id) do nothing
                """,
                (r.prediction_id, r.outcome.value, r.actual_value, Jsonb(r.resolution_detail)),
            )
            return cur.rowcount == 1


class CriticScoreRepo:
    def __init__(self, db: Db) -> None:
        self._db = db

    def insert(
        self,
        debate_id: UUID,
        agent_id: str,
        critic_model: str,
        rubric: dict[str, Any],
        composite: float,
    ) -> None:
        self._db.execute(
            """
            insert into critic_scores (debate_id, agent_id, critic_model, rubric, composite)
            values (%s, %s, %s, %s, %s)
            on conflict (debate_id, agent_id) do nothing
            """,
            (debate_id, agent_id, critic_model, Jsonb(rubric), composite),
        )

    def for_experiment(self, experiment_id: str) -> list[dict[str, Any]]:
        return self._db.fetch_all(
            """
            select c.debate_id, c.agent_id, c.composite, c.rubric
            from critic_scores c
            join debates d on d.id = c.debate_id
            join sessions s on s.id = d.session_id
            where s.experiment_id = %s
            """,
            (experiment_id,),
        )


class ReflectionRepo:
    def __init__(self, db: Db) -> None:
        self._db = db

    def insert(
        self,
        agent_id: str,
        prediction_id: UUID,
        experiment_id: str,
        polarity: str,
        body: dict[str, Any],
        embedding: list[float],
    ) -> UUID:
        row = self._db.fetch_one(
            """
            insert into reflections (agent_id, prediction_id, experiment_id, polarity, body, embedding)
            values (%s, %s, %s, %s, %s, %s)
            returning id
            """,
            (agent_id, prediction_id, experiment_id, polarity, Jsonb(body), embedding),
        )
        assert row is not None
        return row["id"]

    def search(
        self,
        agent_id: str,
        experiment_id: str,
        embedding: list[float],
        k: int = 3,
    ) -> list[dict[str, Any]]:
        """Top-k by cosine similarity, scoped to the agent's own experiment
        (replay must never retrieve live reflections)."""
        return self._db.fetch_all(
            """
            select id, polarity, body, created_at,
                   1 - (embedding <=> %s::vector) as similarity
            from reflections
            where agent_id = %s and experiment_id = %s
            order by embedding <=> %s::vector
            limit %s
            """,
            (str(embedding), agent_id, experiment_id, str(embedding), k),
        )

    def count(self, experiment_id: str) -> int:
        row = self._db.fetch_one(
            "select count(*) as n from reflections where experiment_id = %s",
            (experiment_id,),
        )
        return int(row["n"]) if row else 0

    def for_agent(
        self, agent_id: str, experiment_id: str, polarity: str | None = None
    ) -> list[dict[str, Any]]:
        sql = "select id, polarity, body, created_at from reflections where agent_id = %s and experiment_id = %s"
        params: list[Any] = [agent_id, experiment_id]
        if polarity:
            sql += " and polarity = %s"
            params.append(polarity)
        sql += " order by created_at"
        return self._db.fetch_all(sql, tuple(params))


class AgentScoreRepo:
    def __init__(self, db: Db) -> None:
        self._db = db

    def upsert(self, row: AgentScoreRow) -> None:
        self._db.execute(
            """
            insert into agent_scores (
              experiment_id, agent_id, window_kind, as_of, n, brier, log_loss,
              ece, bins, vs_baseline_coin, vs_baseline_baserate, ci_low, ci_high
            ) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
            on conflict (experiment_id, agent_id, window_kind, as_of) do update set
              n = excluded.n, brier = excluded.brier, log_loss = excluded.log_loss,
              ece = excluded.ece, bins = excluded.bins,
              vs_baseline_coin = excluded.vs_baseline_coin,
              vs_baseline_baserate = excluded.vs_baseline_baserate,
              ci_low = excluded.ci_low, ci_high = excluded.ci_high
            """,
            (
                row.experiment_id,
                row.agent_id,
                row.window_kind,
                row.as_of,
                row.n,
                row.brier,
                row.log_loss,
                row.ece,
                Jsonb(row.bins) if row.bins is not None else None,
                row.vs_baseline_coin,
                row.vs_baseline_baserate,
                row.ci_low,
                row.ci_high,
            ),
        )

    def latest(self, experiment_id: str, agent_id: str, window_kind: str) -> dict[str, Any] | None:
        return self._db.fetch_one(
            """
            select * from agent_scores
            where experiment_id = %s and agent_id = %s and window_kind = %s
            order by as_of desc limit 1
            """,
            (experiment_id, agent_id, window_kind),
        )


class RunRepo:
    def __init__(self, db: Db) -> None:
        self._db = db

    def start(self, kind: str, experiment_id: str | None) -> UUID:
        row = self._db.fetch_one(
            "insert into runs (kind, experiment_id, status) values (%s, %s, 'running') returning id",
            (kind, experiment_id),
        )
        assert row is not None
        return row["id"]

    def finish(
        self,
        run_id: UUID,
        status: str,
        detail: dict[str, Any] | None = None,
        tokens_in: int = 0,
        tokens_out: int = 0,
        cost_usd: float = 0.0,
    ) -> None:
        self._db.execute(
            """
            update runs set status = %s, detail = %s, tokens_in = %s,
              tokens_out = %s, cost_usd = %s, finished_at = now()
            where id = %s
            """,
            (status, Jsonb(detail or {}), tokens_in, tokens_out, cost_usd, run_id),
        )

    def month_to_date_cost(self, now: datetime | None = None) -> float:
        now = now or datetime.now(UTC)
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        row = self._db.fetch_one(
            "select coalesce(sum(cost_usd), 0) as total from runs where started_at >= %s",
            (month_start,),
        )
        return float(row["total"]) if row else 0.0


class ResearchMetricRepo:
    def __init__(self, db: Db) -> None:
        self._db = db

    def upsert(self, experiment_id: str, metric: str, as_of: date, value: dict[str, Any]) -> None:
        self._db.execute(
            """
            insert into research_metrics (experiment_id, metric, as_of, value)
            values (%s, %s, %s, %s)
            on conflict (experiment_id, metric, as_of) do update set value = excluded.value
            """,
            (experiment_id, metric, as_of, Jsonb(value)),
        )


class EvolutionReportRepo:
    def __init__(self, db: Db) -> None:
        self._db = db

    def insert(self, report: dict[str, Any]) -> UUID:
        row = self._db.fetch_one(
            """
            insert into evolution_reports (
              agent_id, old_version, new_version, control_experiment,
              treatment_experiment, brier_delta, ci_low, ci_high,
              n_control, n_treatment, verdict, detail
            ) values (%(agent_id)s, %(old_version)s, %(new_version)s,
                      %(control_experiment)s, %(treatment_experiment)s,
                      %(brier_delta)s, %(ci_low)s, %(ci_high)s,
                      %(n_control)s, %(n_treatment)s, %(verdict)s, %(detail)s)
            returning id
            """,
            {**report, "detail": Jsonb(report.get("detail") or {})},
        )
        assert row is not None
        return row["id"]


class Repos:
    """Convenience aggregate handed through the engine."""

    def __init__(self, db: Db) -> None:
        self.db = db
        self.experiments = ExperimentRepo(db)
        self.sessions = SessionRepo(db)
        self.debates = DebateRepo(db)
        self.debate_events = DebateEventRepo(db)
        self.prompt_versions = PromptVersionRepo(db)
        self.predictions = PredictionRepo(db)
        self.resolutions = ResolutionRepo(db)
        self.critic_scores = CriticScoreRepo(db)
        self.reflections = ReflectionRepo(db)
        self.agent_scores = AgentScoreRepo(db)
        self.runs = RunRepo(db)
        self.research_metrics = ResearchMetricRepo(db)
        self.evolution_reports = EvolutionReportRepo(db)


def row_to_json_safe(row: dict[str, Any]) -> dict[str, Any]:
    """Convert DB row values (Decimal, date, UUID) into JSON-serializable types."""
    return json.loads(json.dumps(row, default=str))
