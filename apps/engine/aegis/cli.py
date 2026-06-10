"""Aegis CLI: `aegis session|resolve|reflect|score|replay|evolve|audit|seed|migrate`."""

from __future__ import annotations

import asyncio
import json
from datetime import date, datetime
from typing import TYPE_CHECKING, cast

import typer

from aegis.obs.logging import configure_logging

if TYPE_CHECKING:
    from aegis.data.broker import DataBroker
    from aegis.data.bundle import DataMode

app = typer.Typer(help="Aegis — agents that keep score.", no_args_is_help=True)


def _date(value: str | None) -> date | None:
    return datetime.strptime(value, "%Y-%m-%d").date() if value else None


@app.callback()
def _setup(verbose: bool = typer.Option(False, "--verbose", "-v")) -> None:
    configure_logging("DEBUG" if verbose else "INFO", json_output=False)


@app.command()
def migrate() -> None:
    """Apply db/migrations/*.sql and refresh presentation views."""
    from aegis.ledger.migrate import apply_migrations
    from aegis.settings import get_settings

    settings = get_settings()
    applied = apply_migrations(settings.database_url, settings.aegis_migrations_dir)
    typer.echo(f"applied: {applied or 'nothing new'} (views refreshed)")


@app.command()
def session(
    as_of: str | None = typer.Option(None, help="YYYY-MM-DD; default latest completed"),
    experiment: str = typer.Option("live"),
    data: str = typer.Option("real", help="real | synthetic"),
    k: int | None = typer.Option(None),
) -> None:
    """Run one full debate session (FR-OPS-1, 21:30 UTC daily)."""
    from aegis.bootstrap import build_app
    from aegis.ops import run_live_session

    application = build_app()
    try:
        result = asyncio.run(
            run_live_session(
                application,
                experiment,
                _date(as_of),
                cast("DataMode", data),
                k=k,
            )
        )
        typer.echo(
            f"session {result.status}: as_of={result.as_of} shortlist={result.shortlisted} "
            f"debates={len(result.debates)} cost=${result.cost_usd:.4f}"
        )
        if result.errors:
            typer.echo(f"errors: {result.errors}")
        raise typer.Exit(0 if result.status in ("complete", "skipped") else 1)
    finally:
        application.close()


@app.command()
def resolve(
    as_of: str | None = typer.Option(None),
    experiment: str = typer.Option("live"),
    data: str = typer.Option("real"),
) -> None:
    """Resolve expired predictions and materialize scores (02:00 UTC nightly)."""
    from aegis.bootstrap import build_app
    from aegis.ops import run_resolution_and_scoring

    application = build_app()
    try:
        batch = run_resolution_and_scoring(application, experiment, _date(as_of), data)  # type: ignore[arg-type]
        typer.echo(
            f"resolved={batch.resolved} voided={batch.voided} skipped={batch.skipped} "
            f"outcomes={batch.outcomes}"
        )
    finally:
        application.close()


@app.command()
def reflect(
    as_of: str | None = typer.Option(None),
    experiment: str = typer.Option("live"),
    data: str = typer.Option("real"),
) -> None:
    """Write critic post-mortems on notable resolutions (03:00 UTC nightly)."""
    from aegis.bootstrap import build_app
    from aegis.ops import run_reflection_batch

    application = build_app()
    try:
        n = asyncio.run(run_reflection_batch(application, experiment, _date(as_of), data))  # type: ignore[arg-type]
        typer.echo(f"reflections written: {n}")
    finally:
        application.close()


@app.command()
def replay(
    start: str = typer.Option(...),
    end: str = typer.Option(...),
    experiment: str = typer.Option(...),
    k: int = typer.Option(5),
    seed: int = typer.Option(42),
    data: str = typer.Option("synthetic", help="synthetic | real"),
    blind: bool = typer.Option(False, "--blind"),
    reflections: bool = typer.Option(True, "--reflections/--no-reflections"),
    resume: bool = typer.Option(False, "--resume"),
    confirm: bool = typer.Option(False, "--confirm"),
) -> None:
    """Historical day-by-day simulation into an isolated experiment (FR-REPLAY-1)."""
    from aegis.bootstrap import build_app
    from aegis.llm.factory import model_for_stage
    from aegis.reflect.retriever import make_reflection_search
    from aegis.reflect.writer import ReflectionEngine
    from aegis.replay.cost import project
    from aegis.replay.loop import ReplayConfig, run_replay

    application = build_app()
    try:
        start_d, end_d = _date(start), _date(end)
        assert start_d and end_d
        n_days = len(application.calendar.trading_days(start_d, end_d))
        provider = application.settings.aegis_llm_provider
        projection = project(n_days, k, application.budget_config, provider)
        typer.echo(f"cost projection: {projection.summary()}")
        threshold = float(
            application.budget_config.get("limits", {}).get("replay_confirm_threshold_usd", 5.0)
        )
        if projection.est_usd > threshold and not confirm:
            typer.echo(f"projected cost > ${threshold:.2f}: re-run with --confirm")
            raise typer.Exit(2)

        engine = ReflectionEngine(
            repos=application.repos,
            llm=application.llm,
            embedder=application.embedder,
            reflection_prompt=(
                application.settings.aegis_prompts_dir / "reflection" / "v1.md"
            ).read_text(),
            scoring_config=application.scoring_config,
            budget_config=application.budget_config,
            universe=application.universe,
            reflect_model=model_for_stage(application.budget_config, "reflect"),
            seed=seed,
        )

        async def reflection_hook(experiment_id: str, day: date, broker: DataBroker) -> None:
            await engine.run_batch(experiment_id, day, broker)

        cfg = ReplayConfig(
            experiment_id=experiment,
            start=start_d,
            end=end_d,
            universe=application.universe,
            sector_map=application.sector_map,
            k=k,
            seed=seed,
            data_mode=data,
            blind=blind,
            aliases=application.settings.alias_map,
            resume=resume,
            screen_weights=application.settings.universe_config.get("screen_weights"),
        )
        report = asyncio.run(
            run_replay(
                cfg,
                llm=application.llm,
                repos=application.repos,
                cache=application.cache,
                bundle=application.bundle(data),  # type: ignore[arg-type]
                calendar=application.calendar,
                prompts=application.prompts,
                budget_config=application.budget_config,
                scoring_config=application.scoring_config,
                nightly_hooks=[reflection_hook] if reflections else [],
                reflection_search_factory=(
                    (
                        lambda broker: make_reflection_search(
                            application.repos, application.embedder, experiment
                        )
                    )
                    if reflections
                    else None
                ),
                on_day_complete=lambda day, i, total: typer.echo(
                    f"  [{i}/{total}] {day}", err=True
                ),
            )
        )
        typer.echo(json.dumps(report.__dict__, default=str, indent=2))
    finally:
        application.close()


@app.command()
def evolve(
    agent: str = typer.Option(..., help="technical | fundamental | sentiment"),
    experiment: str = typer.Option(..., help="experiment whose reflections to distill"),
    tag: str = typer.Option(..., help="A/B experiment tag"),
    window_start: str = typer.Option(..., help="held-out replay window start"),
    window_end: str = typer.Option(...),
    k: int = typer.Option(3),
    seed: int = typer.Option(42),
) -> None:
    """Distill reflections into a candidate prompt and A/B-replay it (FR-IMPROVE-3).

    The candidate NEVER auto-deploys: review the report, then save the candidate
    body as prompts/<agent>/v<N+1>.md yourself to deploy."""
    from aegis.bootstrap import build_app
    from aegis.evolve.ab import run_ab_comparison
    from aegis.evolve.distill import distill
    from aegis.llm.factory import model_for_stage
    from aegis.replay.loop import ReplayConfig

    application = build_app()
    try:
        result = asyncio.run(
            distill(
                application.repos,
                application.llm,
                agent,
                experiment,
                application.prompts[agent],
                model_for_stage(application.budget_config, "critique"),
                seed=seed,
            )
        )
        typer.echo(
            f"distilled {len(result.amendments)} amendments "
            f"from {result.n_reflections_used} reflections:"
        )
        for a in result.amendments:
            typer.echo(f"  - {a['rule']}")

        base_cfg = ReplayConfig(
            experiment_id="placeholder",
            start=_date(window_start),  # type: ignore[arg-type]
            end=_date(window_end),  # type: ignore[arg-type]
            universe=application.universe,
            sector_map=application.sector_map,
            k=k,
            seed=seed,
        )
        report = asyncio.run(
            run_ab_comparison(
                agent,
                result.candidate_body,
                tag,
                (_date(window_start), _date(window_end)),  # type: ignore[arg-type]
                base_cfg,
                application.prompts,
                application.repos,
                replay_kwargs=dict(
                    llm=application.llm,
                    cache=application.cache,
                    bundle=application.bundle("synthetic"),
                    calendar=application.calendar,
                    budget_config=application.budget_config,
                    scoring_config=application.scoring_config,
                ),
            )
        )
        typer.echo(json.dumps(report.__dict__, default=str, indent=2))
        candidate_path = application.settings.aegis_prompts_dir / agent / "candidate.md"
        candidate_path.write_text(result.candidate_body)
        typer.echo(
            f"candidate prompt written to {candidate_path} — review the A/B "
            "report, then rename to v<N+1>.md to deploy."
        )
    finally:
        application.close()


@app.command()
def audit(
    experiment: str = typer.Option("live"),
    as_of: str | None = typer.Option(None),
) -> None:
    """Process-outcome correlation, reward-hacking and critic-drift audits."""
    from aegis.bootstrap import build_app
    from aegis.ops import run_audits

    application = build_app()
    try:
        results = asyncio.run(run_audits(application, experiment, _date(as_of)))
        typer.echo(json.dumps(results, default=str, indent=2))
    finally:
        application.close()


@app.command()
def seed(
    days: int = typer.Option(120, help="simulated trading days"),
    experiment: str = typer.Option("demo-replay"),
    start: str = typer.Option("2026-01-02"),
    k: int = typer.Option(5),
    seed_value: int = typer.Option(42, "--seed"),
    reset: bool = typer.Option(False, "--reset", help="wipe the experiment first"),
) -> None:
    """Seed the demo (UC7): a full mock replay with reflections + audits, $0,
    no API keys needed. Everything the dashboard shows is computed by the real
    engine over this ledger — nothing is faked downstream."""
    from aegis.bootstrap import build_app
    from aegis.ledger.migrate import apply_migrations
    from aegis.llm.factory import model_for_stage
    from aegis.ops import run_audits
    from aegis.reflect.retriever import make_reflection_search
    from aegis.reflect.writer import ReflectionEngine
    from aegis.replay.loop import ReplayConfig, run_replay
    from aegis.settings import get_settings

    settings = get_settings()
    apply_migrations(settings.database_url, settings.aegis_migrations_dir)
    application = build_app(settings)
    try:
        if reset and application.repos.experiments.exists(experiment):
            application.repos.experiments.delete_namespace(experiment)
            typer.echo(f"wiped experiment '{experiment}'")
        if application.repos.experiments.exists(experiment):
            typer.echo(f"experiment '{experiment}' already seeded — use --reset to redo")
            raise typer.Exit(0)

        start_d = _date(start)
        assert start_d
        trading_days = application.calendar.trading_days(
            start_d, start_d.replace(year=start_d.year + 2)
        )[:days]
        end_d = trading_days[-1]
        typer.echo(f"seeding {days} trading days {start_d} → {end_d} (mock, $0)")

        engine = ReflectionEngine(
            repos=application.repos,
            llm=application.llm,
            embedder=application.embedder,
            reflection_prompt=(settings.aegis_prompts_dir / "reflection" / "v1.md").read_text(),
            scoring_config=application.scoring_config,
            budget_config=application.budget_config,
            universe=application.universe,
            reflect_model=model_for_stage(application.budget_config, "reflect"),
            seed=seed_value,
        )

        async def reflection_hook(experiment_id: str, day: date, broker: DataBroker) -> None:
            await engine.run_batch(experiment_id, day, broker)

        cfg = ReplayConfig(
            experiment_id=experiment,
            start=start_d,
            end=end_d,
            universe=application.universe,
            sector_map=application.sector_map,
            k=k,
            seed=seed_value,
            data_mode="synthetic",
            narrative_enabled=True,
            screen_weights=settings.universe_config.get("screen_weights"),
        )
        report = asyncio.run(
            run_replay(
                cfg,
                llm=application.llm,
                repos=application.repos,
                cache=application.cache,
                bundle=application.bundle("synthetic"),
                calendar=application.calendar,
                prompts=application.prompts,
                budget_config=application.budget_config,
                scoring_config=application.scoring_config,
                nightly_hooks=[reflection_hook],
                reflection_search_factory=lambda broker: make_reflection_search(
                    application.repos, application.embedder, experiment
                ),
                on_day_complete=lambda day, i, total: typer.echo(
                    f"  [{i}/{total}] {day}", err=True
                ),
            )
        )
        asyncio.run(run_audits(application, experiment, end_d))
        typer.echo(json.dumps(report.__dict__, default=str, indent=2))
        typer.echo("demo seeded — open the dashboard and select this experiment.")
    finally:
        application.close()


if __name__ == "__main__":
    app()
