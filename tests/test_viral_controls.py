from __future__ import annotations

from pathlib import Path

import foxboo_signal.scheduler as scheduler_module
from foxboo_signal.analytics.candidates import generate_trend_candidates
from foxboo_signal.analytics.features import extract_project_features
from foxboo_signal.analytics.trends import compute_trend_observations
from foxboo_signal.ingest.manual import import_json
from foxboo_signal.pipeline import open_repository
from foxboo_signal.scheduler import create_viral_schedule, run_due_viral_schedules
from foxboo_signal.strategy.viral_scoring import score_viral_trends

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "viral_social_items.json"


def _seed(tmp_path: Path):
    repo = open_repository(tmp_path / "controls.sqlite3")
    project = repo.create_project("Viral controls")
    imported = import_json(repo, project.id, FIXTURE, source_name="viral_fixture")
    assert imported.content_items_created == 6
    return repo, project


def test_watchlist_boosts_matching_trend_candidates_and_scores(tmp_path: Path) -> None:
    repo, project = _seed(tmp_path)
    watchlist = repo.upsert_watchlist(
        project_id=project.id,
        name="Priority tags",
        watchlist_type="hashtag",
        values=["PocketEspresso"],
    )
    extract_project_features(repo, project.id)
    generate_trend_candidates(repo, project.id)
    compute_trend_observations(repo, project.id)
    score_viral_trends(repo, project.id)

    candidate = next(
        item for item in repo.list_trend_candidates(project.id) if item.normalized_label == "#pocketespresso"
    )
    scores = [score for score in repo.list_scores(project.id) if score.target_id == candidate.id]

    assert candidate.metadata["watchlist_matches"][0]["watchlist_id"] == watchlist.id
    assert candidate.metadata["watchlist_boost"] > 0
    assert any(score.components.get("watchlist_boost", 0) > 0 for score in scores)


def test_schedule_create_list_and_due_runner(tmp_path: Path) -> None:
    repo, project = _seed(tmp_path)
    schedule = create_viral_schedule(
        repo,
        project.id,
        name="daily",
        interval_seconds=3600,
        bucket="day",
        graph_type="none",
        next_run_at="2026-05-09T00:00:00+00:00",
    )

    result = run_due_viral_schedules(repo, now="2026-05-09T01:00:00+00:00")
    updated = repo.list_viral_schedules(project.id)[0]

    assert schedule.id == updated.id
    assert result["due_count"] == 1
    assert result["runs"][0]["job_id"]
    assert updated.iterations_run == 1
    assert updated.last_job_id == result["runs"][0]["job_id"]
    assert updated.next_run_at == "2026-05-09T02:00:00+00:00"


def test_due_runner_isolates_failed_schedule_and_leases_claims(
    tmp_path: Path,
    monkeypatch,
) -> None:
    repo, project = _seed(tmp_path)
    create_viral_schedule(
        repo,
        project.id,
        name="daily-a",
        interval_seconds=3600,
        bucket="day",
        graph_type="none",
        next_run_at="2026-05-09T01:00:00+00:00",
    )
    create_viral_schedule(
        repo,
        project.id,
        name="daily-b",
        interval_seconds=3600,
        bucket="day",
        graph_type="none",
        next_run_at="2026-05-09T01:00:00+00:00",
    )
    calls = 0

    def fake_pipeline(repo_arg, project_id, **kwargs):  # type: ignore[no-untyped-def]
        nonlocal calls
        calls += 1
        if calls == 1:
            raise RuntimeError("first schedule failed")
        job = repo_arg.create_job(project_id=project_id, job_type="viral_pipeline", progress_total=1)
        repo_arg.update_job(
            job.id,
            status="succeeded",
            progress_current=1,
            progress_total=1,
            eta_seconds=0,
            output_data={"last_cursor": "fake_pipeline_finished"},
        )
        return {"job_id": job.id, "project_id": project_id, "result": {"ok": True}}

    monkeypatch.setattr(scheduler_module, "run_viral_pipeline", fake_pipeline)

    result = run_due_viral_schedules(
        repo,
        now="2026-05-09T01:00:00+00:00",
        lease_seconds=600,
    )
    duplicate = run_due_viral_schedules(
        repo,
        now="2026-05-09T01:00:00+00:00",
        lease_seconds=600,
    )
    schedules = repo.list_viral_schedules(project.id)
    leased = next(schedule for schedule in schedules if schedule.iterations_run == 0)
    completed = next(schedule for schedule in schedules if schedule.iterations_run == 1)

    assert calls == 2
    assert result["due_count"] == 2
    assert len(result["runs"]) == 1
    assert len(result["errors"]) == 1
    assert result["errors"][0]["error_message"] == "first schedule failed"
    assert duplicate["due_count"] == 0
    assert completed.next_run_at == "2026-05-09T02:00:00+00:00"
    assert leased.next_run_at == "2026-05-09T01:10:00+00:00"
    assert leased.metadata["lease"]["lease_until"] == "2026-05-09T01:10:00+00:00"
