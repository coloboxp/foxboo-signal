"""FoxBoo Signal command line interface."""

import json
import inspect
from pathlib import Path
from typing import Annotated, Any, Optional

import typer
from typer.core import TyperArgument, TyperOption

from . import __version__
from .analytics.candidates import generate_trend_candidates
from .analytics.features import extract_project_features
from .analytics.origins import trace_trend_origins
from .analytics.propagation import build_propagation_graph
from .analytics.trends import compute_trend_observations
from .collectors.providers import (
    ProviderPullRequest,
    collect_provider_signals,
    provider_connection_rows,
)
from .collectors.social import SocialPullRequest, pull_social_source
from .collectors.service import collect_product_page, collect_webpage, disabled_collector
from .ingest.manual import import_csv, import_json, import_markdown, import_url_list
from .mcp_server import run_scan_niche
from .pipeline import open_repository, project_status, run_analysis, run_niche_report
from .scheduler import create_viral_schedule, run_due_viral_schedules
from .sources import connection_rows, test_source_connection
from .strategy.reports import generate_viral_radar_report
from .strategy.viral_scoring import score_viral_trends
from .viral_pipeline import run_viral_pipeline

if len(inspect.signature(TyperArgument.make_metavar).parameters) == 1:
    def _click_compatible_make_metavar(self: TyperArgument, ctx: Any = None) -> str:
        if self.metavar is not None:
            return self.metavar
        var = (self.name or "").upper()
        if not self.required:
            var = f"[{var}]"
        try:
            type_var = self.type.get_metavar(self, ctx)
        except TypeError:  # pragma: no cover - old Click compatibility.
            type_var = self.type.get_metavar(self)
        if type_var:
            var += f":{type_var}"
        if self.nargs != 1:
            var += "..."
        return var

    TyperArgument.make_metavar = _click_compatible_make_metavar  # type: ignore[method-assign]

if len(inspect.signature(TyperOption.make_metavar).parameters) == 2:

    def _click_compatible_option_make_metavar(self: TyperOption, ctx: Any = None) -> str:
        if self.metavar is not None:
            return self.metavar
        type_var = self.type.get_metavar(param=self, ctx=ctx)
        metavar = type_var or self.type.name.upper()
        if self.nargs != 1:
            metavar += "..."
        return metavar

    TyperOption.make_metavar = _click_compatible_option_make_metavar  # type: ignore[method-assign]

app = typer.Typer(
    add_completion=False,
    invoke_without_command=True,
    help="FoxBoo Signal local analytics pipeline.",
)
project_app = typer.Typer(help="Project commands.")
import_app = typer.Typer(help="Manual import commands.")
collect_app = typer.Typer(help="Safe public-source collection commands.")
source_app = typer.Typer(help="Source connection commands.")
report_app = typer.Typer(help="Report commands.")
scan_app = typer.Typer(help="Bounded scan commands.")
viral_app = typer.Typer(help="Viral intelligence commands.")
viral_provider_app = typer.Typer(help="Paid provider adapter commands.")
viral_watchlist_app = typer.Typer(help="Watchlist commands.")
viral_schedule_app = typer.Typer(help="Local scheduler commands.")

app.add_typer(project_app, name="project")
app.add_typer(import_app, name="import")
app.add_typer(collect_app, name="collect")
app.add_typer(source_app, name="sources")
app.add_typer(report_app, name="report")
app.add_typer(scan_app, name="scan")
app.add_typer(viral_app, name="viral")
viral_app.add_typer(viral_provider_app, name="provider")
viral_app.add_typer(viral_watchlist_app, name="watchlist")
viral_app.add_typer(viral_schedule_app, name="schedule")

DbOption = Annotated[Optional[Path], typer.Option("--db", help="SQLite database path.")]
JsonOption = typer.Option(False, "--json", help="Print machine-readable JSON.")


@app.callback()
def main(
    ctx: typer.Context,
    version: bool = typer.Option(
        False,
        "--version",
        help="Show the application version and exit.",
        is_eager=True,
    ),
) -> None:
    """FoxBoo Signal CLI."""
    if version:
        typer.echo(__version__)
        raise typer.Exit()
    if ctx.invoked_subcommand is None:
        typer.echo(ctx.get_help())
        raise typer.Exit()


@app.command()
def version() -> None:
    """Print the FoxBoo Signal version."""
    typer.echo(__version__)


@app.command()
def health(db: DbOption = None, json_output: bool = JsonOption) -> None:
    """Check that the local runtime and database are usable."""
    repo = open_repository(db)
    result = {
        "ok": True,
        "version": __version__,
        "projects": len(repo.list_projects()),
        "db_path": str(db) if db else "default",
    }
    _emit(result, json_output=json_output)


@project_app.command("create")
def project_create(
    name: Annotated[str, typer.Argument(..., help="Project name.")],
    category: Annotated[Optional[str], typer.Option("--category", help="Market category.")] = None,
    country: Annotated[Optional[str], typer.Option("--country", help="Country or region.")] = None,
    target_audience: Annotated[
        Optional[str], typer.Option("--target-audience", help="Target audience.")
    ] = None,
    db: DbOption = None,
    json_output: bool = JsonOption,
) -> None:
    """Create a research project."""
    repo = open_repository(db)
    project = repo.create_project(
        name,
        category=category,
        country=country,
        target_audience=target_audience,
    )
    _emit({"project_id": project.id, "project": project.model_dump()}, json_output=json_output)


@project_app.command("list")
def project_list(db: DbOption = None, json_output: bool = JsonOption) -> None:
    """List projects."""
    repo = open_repository(db)
    _emit({"projects": [project.model_dump() for project in repo.list_projects()]}, json_output=json_output)


@project_app.command("status")
def project_status_command(
    project_id: Annotated[str, typer.Argument(..., help="Project ID.")],
    db: DbOption = None,
    json_output: bool = JsonOption,
) -> None:
    """Show project counts and recent jobs."""
    repo = open_repository(db)
    _emit(project_status(repo, project_id), json_output=json_output)


@import_app.command("csv")
def import_csv_command(
    project_id: Annotated[str, typer.Argument(..., help="Project ID.")],
    path: Annotated[Path, typer.Argument(..., help="CSV file path.", exists=True, file_okay=True)],
    source: Annotated[Optional[str], typer.Option("--source", help="Source name.")] = None,
    db: DbOption = None,
    json_output: bool = JsonOption,
) -> None:
    """Import rows from a CSV file."""
    repo = open_repository(db)
    result = import_csv(repo, project_id, path, source_name=source)
    _emit(result.model_dump(), json_output=json_output)


@import_app.command("json")
def import_json_command(
    project_id: Annotated[str, typer.Argument(..., help="Project ID.")],
    path: Annotated[Path, typer.Argument(..., help="JSON file path.", exists=True, file_okay=True)],
    source: Annotated[Optional[str], typer.Option("--source", help="Source name.")] = None,
    db: DbOption = None,
    json_output: bool = JsonOption,
) -> None:
    """Import rows from a JSON file."""
    repo = open_repository(db)
    result = import_json(repo, project_id, path, source_name=source)
    _emit(result.model_dump(), json_output=json_output)


@import_app.command("markdown")
def import_markdown_command(
    project_id: Annotated[str, typer.Argument(..., help="Project ID.")],
    path: Annotated[Path, typer.Argument(..., help="Markdown file path.", exists=True, file_okay=True)],
    source: Annotated[Optional[str], typer.Option("--source", help="Source name.")] = None,
    db: DbOption = None,
    json_output: bool = JsonOption,
) -> None:
    """Import one Markdown document."""
    repo = open_repository(db)
    result = import_markdown(repo, project_id, path, source_name=source)
    _emit(result.model_dump(), json_output=json_output)


@import_app.command("urls")
def import_urls_command(
    project_id: Annotated[str, typer.Argument(..., help="Project ID.")],
    urls: Annotated[list[str], typer.Argument(..., help="HTTPS URLs to queue.")],
    source: Annotated[Optional[str], typer.Option("--source", help="Source name.")] = None,
    db: DbOption = None,
    json_output: bool = JsonOption,
) -> None:
    """Queue URLs for later collection."""
    repo = open_repository(db)
    result = import_url_list(repo, project_id, urls, source_name=source)
    _emit(result.model_dump(), json_output=json_output)


@collect_app.command("webpage")
def collect_webpage_command(
    project_id: Annotated[str, typer.Argument(..., help="Project ID.")],
    url: Annotated[str, typer.Argument(..., help="Public HTTPS URL.")],
    source: Annotated[Optional[str], typer.Option("--source", help="Source name.")] = None,
    db: DbOption = None,
    json_output: bool = JsonOption,
) -> None:
    """Collect one public webpage."""
    repo = open_repository(db)
    result = collect_webpage(repo, project_id, url, source_name=source, enabled=True)
    _emit(result.model_dump(), json_output=json_output)


@collect_app.command("product")
def collect_product_command(
    project_id: Annotated[str, typer.Argument(..., help="Project ID.")],
    url: Annotated[str, typer.Argument(..., help="Public HTTPS product URL.")],
    db: DbOption = None,
    json_output: bool = JsonOption,
) -> None:
    """Collect one public product page."""
    repo = open_repository(db)
    _emit(collect_product_page(repo, project_id, url, enabled=True), json_output=json_output)


@collect_app.command("source")
def collect_source_command(
    name: Annotated[
        str,
        typer.Argument(..., help="instagram, tiktok, facebook, meta_content_library, x, youtube, reddit, google_trends."),
    ],
    project_id: Annotated[Optional[str], typer.Option("--project-id", help="Project ID to pull into.")] = None,
    query: Annotated[Optional[str], typer.Option("--query", help="Search query or keyword.")] = None,
    max_results: Annotated[int, typer.Option("--max-results", help="Maximum results to pull.")] = 25,
    cursor: Annotated[Optional[str], typer.Option("--cursor", help="Resume cursor from a prior job.")] = None,
    db: DbOption = None,
    json_output: bool = JsonOption,
) -> None:
    """Pull an approved social source when local credentials and flags are ready."""
    if not project_id:
        _emit(disabled_collector(name, reason="Pass --project-id to run a job-backed source pull."), json_output=json_output)
        return
    repo = open_repository(db)
    result = pull_social_source(
        repo,
        SocialPullRequest(
            project_id=project_id,
            source=name,
            query=query,
            max_results=max_results,
            cursor=cursor,
        ),
    )
    _emit(result, json_output=json_output)


@source_app.command("status")
def source_status_command(json_output: bool = JsonOption) -> None:
    """Show redacted source connection status."""
    _emit({"sources": connection_rows()}, json_output=json_output)


@source_app.command("test")
def source_test_command(
    source_name: Annotated[str, typer.Argument(..., help="Source name, for example instagram or x.")],
    json_output: bool = JsonOption,
) -> None:
    """Check one source connection without printing secret values."""
    _emit({"source": test_source_connection(source_name)}, json_output=json_output)


@app.command()
def analyze(
    project_id: Annotated[str, typer.Argument(..., help="Project ID.")],
    graph_out: Annotated[Optional[Path], typer.Option("--graph-out", help="Write graph GEXF path.")] = None,
    db: DbOption = None,
    json_output: bool = JsonOption,
) -> None:
    """Normalize, extract insights, cluster topics, build graph, and score."""
    repo = open_repository(db)
    _emit(run_analysis(repo, project_id, graph_export_path=graph_out), json_output=json_output)


@scan_app.command("niche")
def scan_niche_command(
    project_id: Annotated[Optional[str], typer.Option("--project-id", help="Existing project ID.")] = None,
    project_name: Annotated[Optional[str], typer.Option("--project-name", help="Create a project when no ID is given.")] = None,
    category: Annotated[Optional[str], typer.Option("--category", help="Market category for new projects.")] = None,
    country: Annotated[Optional[str], typer.Option("--country", help="Country or region for new projects.")] = None,
    target_audience: Annotated[
        Optional[str], typer.Option("--target-audience", help="Target audience for new projects.")
    ] = None,
    imports: Optional[list[Path]] = typer.Option(
        None,
        "--import",
        help="CSV, JSON, Markdown, or text file to import. Repeat for multiple files.",
        exists=True,
        file_okay=True,
        dir_okay=False,
    ),
    urls: Optional[list[str]] = typer.Option(
        None,
        "--url",
        help="HTTPS URL to queue as evidence without scraping. Repeatable.",
    ),
    source_name: Optional[str] = typer.Option(None, "--source", help="Source name for manual imports."),
    social_source: Annotated[
        Optional[str],
        typer.Option("--social-source", help="Approved source adapter to pull, for example x or google_trends."),
    ] = None,
    provider: Annotated[
        Optional[str],
        typer.Option("--provider", help="Paid provider adapter to pull, for example brandwatch."),
    ] = None,
    query: Annotated[Optional[str], typer.Option("--query", help="Search query or keyword.")] = None,
    max_results: Annotated[int, typer.Option("--max-results", help="Maximum social/provider results.")] = 25,
    since: Annotated[Optional[str], typer.Option("--since", help="Start date/time for source pulls.")] = None,
    until: Annotated[Optional[str], typer.Option("--until", help="End date/time for source pulls.")] = None,
    cursor: Annotated[
        Optional[str],
        typer.Option("--cursor", "--resume-cursor", help="Resume cursor from a prior pull."),
    ] = None,
    run_viral: Annotated[bool, typer.Option("--run-viral", help="Also run the viral intelligence pipeline.")] = False,
    viral_bucket: Annotated[str, typer.Option("--viral-bucket", help="15m, hour, or day.")] = "day",
    out: Annotated[Optional[Path], typer.Option("--out", help="Write the niche Markdown report path.")] = None,
    db: DbOption = None,
    json_output: bool = JsonOption,
) -> None:
    """Create/import/pull, analyze, and report a bounded niche scan."""
    repo = open_repository(db)
    result = run_scan_niche(
        repo,
        project_id=project_id,
        project_name=project_name,
        category=category,
        country=country,
        target_audience=target_audience,
        import_paths=[str(path) for path in imports or []],
        url_list=list(urls or []),
        source_name=source_name,
        social_source=social_source,
        provider=provider,
        query=query,
        max_results=max_results,
        since=since,
        until=until,
        cursor=cursor,
        run_viral=run_viral,
        viral_bucket=viral_bucket,
        output_path=out,
        path_resolver=_resolve_scan_import_path,
    )
    _emit(result, json_output=json_output)


@viral_app.command("run")
def viral_run_command(
    project_id: Annotated[str, typer.Argument(..., help="Project ID.")],
    bucket: Annotated[str, typer.Option("--bucket", help="15m, hour, or day buckets.")] = "day",
    graph_out: Annotated[Optional[Path], typer.Option("--graph-out", help="Write propagation graph GEXF path.")] = None,
    db: DbOption = None,
    json_output: bool = JsonOption,
) -> None:
    """Run the full M15 viral intelligence pipeline."""
    repo = open_repository(db)
    _emit(run_viral_pipeline(repo, project_id, bucket=bucket, graph_export_path=graph_out), json_output=json_output)


@viral_app.command("features")
def viral_features_command(
    project_id: Annotated[str, typer.Argument(..., help="Project ID.")],
    db: DbOption = None,
    json_output: bool = JsonOption,
) -> None:
    """Extract tags, creators, sounds, locations, URLs, and relations."""
    repo = open_repository(db)
    _emit({"project_id": project_id, "result": extract_project_features(repo, project_id)}, json_output=json_output)


@viral_app.command("trends")
def viral_trends_command(
    project_id: Annotated[str, typer.Argument(..., help="Project ID.")],
    bucket: Annotated[str, typer.Option("--bucket", help="15m, hour, or day buckets.")] = "day",
    db: DbOption = None,
    json_output: bool = JsonOption,
) -> None:
    """Generate candidates and compute trend observations."""
    repo = open_repository(db)
    candidates = generate_trend_candidates(repo, project_id)
    observations = compute_trend_observations(repo, project_id, bucket=bucket)
    _emit({"project_id": project_id, "result": {"candidates": candidates, "observations": observations}}, json_output=json_output)


@viral_app.command("origins")
def viral_origins_command(
    project_id: Annotated[str, typer.Argument(..., help="Project ID.")],
    db: DbOption = None,
    json_output: bool = JsonOption,
) -> None:
    """Trace trend origins from available evidence."""
    repo = open_repository(db)
    _emit({"project_id": project_id, "result": trace_trend_origins(repo, project_id)}, json_output=json_output)


@viral_app.command("graph")
def viral_graph_command(
    project_id: Annotated[str, typer.Argument(..., help="Project ID.")],
    graph_out: Annotated[Optional[Path], typer.Option("--graph-out", help="Write propagation graph GEXF path.")] = None,
    db: DbOption = None,
    json_output: bool = JsonOption,
) -> None:
    """Build the directed propagation graph."""
    repo = open_repository(db)
    _emit({"project_id": project_id, "result": build_propagation_graph(repo, project_id, export_path=graph_out)}, json_output=json_output)


@viral_app.command("score")
def viral_score_command(
    project_id: Annotated[str, typer.Argument(..., help="Project ID.")],
    db: DbOption = None,
    json_output: bool = JsonOption,
) -> None:
    """Score viral and pre-viral trend candidates."""
    repo = open_repository(db)
    _emit({"project_id": project_id, "result": score_viral_trends(repo, project_id)}, json_output=json_output)


@viral_app.command("report")
def viral_report_command(
    project_id: Annotated[str, typer.Argument(..., help="Project ID.")],
    db: DbOption = None,
    json_output: bool = JsonOption,
) -> None:
    """Generate a viral radar report from computed M15 data."""
    repo = open_repository(db)
    report = generate_viral_radar_report(repo, project_id)
    _emit({"project_id": project_id, "result": {"report_id": report.id, "title": report.title}}, json_output=json_output)


@viral_provider_app.command("list")
def viral_provider_list_command(json_output: bool = JsonOption) -> None:
    """List paid provider adapter readiness without printing secrets."""
    from .sources.secrets import load_local_env

    _emit({"providers": provider_connection_rows(load_local_env())}, json_output=json_output)


@viral_provider_app.command("collect")
def viral_provider_collect_command(
    project_id: Annotated[str, typer.Argument(..., help="Project ID.")],
    provider: Annotated[str, typer.Argument(..., help="brandwatch, talkwalker, meltwater, sprinklr, or brand24.")],
    query: str = typer.Option(..., "--query", help="Search query, keyword, or Boolean expression."),
    max_results: Annotated[int, typer.Option("--max-results", help="Maximum results to pull.")] = 25,
    since: Annotated[Optional[str], typer.Option("--since", help="Provider start time or date.")] = None,
    until: Annotated[Optional[str], typer.Option("--until", help="Provider end time or date.")] = None,
    cursor: Annotated[Optional[str], typer.Option("--cursor", help="Resume cursor from a prior provider pull.")] = None,
    db: DbOption = None,
    json_output: bool = JsonOption,
) -> None:
    """Collect paid provider mentions through a configured adapter."""
    repo = open_repository(db)
    result = collect_provider_signals(
        repo,
        ProviderPullRequest(
            project_id=project_id,
            provider=provider,
            query=query,
            max_results=max_results,
            since=since,
            until=until,
            cursor=cursor,
        ),
    )
    _emit(result, json_output=json_output)


@viral_watchlist_app.command("create")
def viral_watchlist_create_command(
    project_id: Annotated[str, typer.Argument(..., help="Project ID.")],
    name: Annotated[str, typer.Argument(..., help="Watchlist name.")],
    watchlist_type: str = typer.Option(
        "hashtag",
        "--watchlist-type",
        "--type",
        help="hashtag, keyword, creator, location, sound, url, or competitor.",
    ),
    values: Optional[list[str]] = typer.Option(
        None,
        "--value",
        help="Tracked value. Repeat for multiple values.",
    ),
    inactive: Annotated[bool, typer.Option("--inactive", help="Save disabled.")] = False,
    db: DbOption = None,
    json_output: bool = JsonOption,
) -> None:
    """Create or update a tracked value watchlist."""
    repo = open_repository(db)
    if not values:
        raise typer.BadParameter("Pass at least one --value.")
    watchlist = repo.upsert_watchlist(
        project_id=project_id,
        name=name,
        watchlist_type=watchlist_type,
        values=values,
        active=not inactive,
    )
    _emit({"project_id": project_id, "result": {"watchlist": watchlist.model_dump()}}, json_output=json_output)


@viral_watchlist_app.command("list")
def viral_watchlist_list_command(
    project_id: Annotated[str, typer.Argument(..., help="Project ID.")],
    active_only: Annotated[bool, typer.Option("--active-only", help="Show only active watchlists.")] = False,
    db: DbOption = None,
    json_output: bool = JsonOption,
) -> None:
    """List tracked watchlists for the viral pipeline."""
    repo = open_repository(db)
    active = True if active_only else None
    watchlists = repo.list_watchlists(project_id, active=active)
    _emit(
        {"project_id": project_id, "result": {"watchlists": [item.model_dump() for item in watchlists]}},
        json_output=json_output,
    )


@viral_schedule_app.command("create")
def viral_schedule_create_command(
    project_id: Annotated[str, typer.Argument(..., help="Project ID.")],
    name: Annotated[str, typer.Argument(..., help="Schedule name.")],
    interval_seconds: Annotated[int, typer.Option("--interval-seconds", help="Seconds between runs.")] = 86400,
    bucket: Annotated[str, typer.Option("--bucket", help="15m, hour, or day buckets.")] = "day",
    graph_type: Annotated[str, typer.Option("--graph-type", help="gexf or none.")] = "none",
    inactive: Annotated[bool, typer.Option("--inactive", help="Save disabled.")] = False,
    next_run_at: Annotated[Optional[str], typer.Option("--next-run-at", help="ISO timestamp for first run.")] = None,
    db: DbOption = None,
    json_output: bool = JsonOption,
) -> None:
    """Create or update a local viral pipeline schedule."""
    repo = open_repository(db)
    schedule = create_viral_schedule(
        repo,
        project_id,
        name=name,
        interval_seconds=interval_seconds,
        bucket=bucket,
        graph_type=graph_type,
        active=not inactive,
        next_run_at=next_run_at,
    )
    _emit({"project_id": project_id, "result": {"schedule": schedule.model_dump()}}, json_output=json_output)


@viral_schedule_app.command("list")
def viral_schedule_list_command(
    project_id: Annotated[str, typer.Argument(..., help="Project ID.")],
    db: DbOption = None,
    json_output: bool = JsonOption,
) -> None:
    """List local viral pipeline schedules."""
    repo = open_repository(db)
    schedules = repo.list_viral_schedules(project_id)
    _emit(
        {"project_id": project_id, "result": {"schedules": [item.model_dump() for item in schedules]}},
        json_output=json_output,
    )


@viral_schedule_app.command("run-due")
def viral_schedule_run_due_command(
    now: Annotated[Optional[str], typer.Option("--now", help="ISO timestamp override for tests or backfills.")] = None,
    limit: Annotated[int, typer.Option("--limit", help="Maximum due schedules to run once.")] = 20,
    db: DbOption = None,
    json_output: bool = JsonOption,
) -> None:
    """Run each due local viral schedule once."""
    repo = open_repository(db)
    _emit({"result": run_due_viral_schedules(repo, now=now, limit=limit)}, json_output=json_output)


@report_app.command("niche")
def report_niche_command(
    project_id: Annotated[str, typer.Argument(..., help="Project ID.")],
    out: Annotated[Optional[Path], typer.Option("--out", help="Write Markdown report path.")] = None,
    db: DbOption = None,
    json_output: bool = JsonOption,
) -> None:
    """Generate a niche opportunity report."""
    repo = open_repository(db)
    _emit(run_niche_report(repo, project_id, output_path=out), json_output=json_output)


def _emit(payload: dict[str, Any], *, json_output: bool) -> None:
    if json_output:
        typer.echo(json.dumps(payload, indent=2, sort_keys=True))
        return
    if "project_id" in payload:
        typer.echo(f"project_id: {payload['project_id']}")
    if "job_id" in payload:
        typer.echo(f"job_id: {payload['job_id']}")
    if "result" in payload:
        typer.echo(json.dumps(payload["result"], indent=2, sort_keys=True))
    elif payload.get("ok") is True:
        typer.echo("ok")
    else:
        typer.echo(json.dumps(payload, indent=2, sort_keys=True))


def _resolve_scan_import_path(path_value: str) -> Path:
    path = Path(path_value).expanduser().resolve()
    if not path.is_file():
        raise typer.BadParameter(f"Import path is not a file: {path_value}")
    if path.suffix.lower() not in {".csv", ".json", ".md", ".markdown", ".txt"}:
        raise typer.BadParameter("Scan imports support CSV, JSON, Markdown, and text files only.")
    return path
