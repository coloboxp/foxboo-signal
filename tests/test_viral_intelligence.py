from __future__ import annotations

import json
from pathlib import Path

import pytest

import foxboo_signal.viral_pipeline as viral_pipeline
from foxboo_signal.analytics.candidates import generate_trend_candidates
from foxboo_signal.analytics.features import extract_project_features
from foxboo_signal.analytics.origins import trace_trend_origins
from foxboo_signal.analytics.propagation import build_propagation_graph
from foxboo_signal.analytics.trends import compute_trend_observations
from foxboo_signal.ingest.manual import import_json
from foxboo_signal.pipeline import open_repository
from foxboo_signal.strategy.viral_scoring import score_viral_trends
from foxboo_signal.viral_pipeline import run_viral_pipeline
from foxboo_signal.viral_pipeline import STAGES

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests" / "fixtures" / "viral_social_items.json"


def _seed(tmp_path: Path):
    repo = open_repository(tmp_path / "viral.sqlite3")
    project = repo.create_project("Viral coffee", category="coffee")
    imported = import_json(repo, project.id, FIXTURE, source_name="viral_fixture")
    assert imported.content_items_created == 6
    return repo, project


def test_viral_feature_extraction_stores_tags_locations_sounds_and_relations(tmp_path: Path) -> None:
    repo, project = _seed(tmp_path)

    result = extract_project_features(repo, project.id)
    entities = repo.list_content_item_entities(project.id)
    features = repo.list_content_item_features(project.id)
    relations = repo.list_item_relations(project.id)

    assert result["items_processed"] == 6
    assert {entity.normalized_value for entity in entities} >= {
        "#pocketespresso",
        "#travelcoffee",
        "new york",
        "snd_foam",
    }
    assert any(feature.location_name == "New York" for feature in features)
    assert any(feature.sound_id == "snd_foam" for feature in features)
    assert any(relation["relation_type"] == "reply" for relation in relations)


def test_trend_candidates_observations_origins_and_scores(tmp_path: Path) -> None:
    repo, project = _seed(tmp_path)
    extract_project_features(repo, project.id)

    candidates_result = generate_trend_candidates(repo, project.id)
    observations_result = compute_trend_observations(repo, project.id, bucket="day")
    origins_result = trace_trend_origins(repo, project.id)
    graph = build_propagation_graph(repo, project.id)
    scores_result = score_viral_trends(repo, project.id)

    candidates = repo.list_trend_candidates(project.id)
    primary = next(candidate for candidate in candidates if candidate.normalized_label == "#pocketespresso")
    observations = repo.list_trend_observations(project.id, candidate_id=primary.id)
    origins = repo.list_origin_candidates(project.id, candidate_id=primary.id)
    scores = [score for score in repo.list_scores(project.id) if score.target_id == primary.id]

    assert candidates_result["candidates_created"] >= 3
    assert observations_result["observations_created"] >= 1
    assert origins_result["origins_created"] >= 1
    assert graph["nodes"] > 0
    assert graph["edges"] > 0
    assert scores_result["scores_created"] >= 2
    assert primary.evidence_item_ids
    assert max(observation.mention_count for observation in observations) >= 3
    assert origins[0].origin_type in {"earliest_observed", "proven_relation_origin", "probable_origin"}
    assert {score.score_name for score in scores} >= {"viral", "pre_viral"}


def test_full_viral_pipeline_is_job_backed_and_idempotent(tmp_path: Path) -> None:
    repo, project = _seed(tmp_path)
    graph_path = tmp_path / "viral.gexf"

    first = run_viral_pipeline(repo, project.id, graph_export_path=graph_path)
    counts_after_first = repo.project_counts(project.id)
    second = run_viral_pipeline(repo, project.id)
    counts_after_second = repo.project_counts(project.id)

    assert first["job_id"]
    assert second["job_id"]
    assert first["result"]["report"]["report_id"]
    assert graph_path.exists()
    assert counts_after_first["content_item_features"] == counts_after_second["content_item_features"]
    assert counts_after_first["trend_candidates"] == counts_after_second["trend_candidates"]
    assert counts_after_second["origin_candidates"] >= counts_after_first["origin_candidates"]
    latest_job = repo.list_jobs(project.id)[0]
    assert latest_job.status == "succeeded"
    assert latest_job.progress_current == len(STAGES)
    assert latest_job.progress_total == len(STAGES)
    assert latest_job.eta_seconds == 0
    assert latest_job.output["last_cursor"] == "viral_pipeline_finished"
    rows = repo.connection.execute(
        """
        SELECT stage, status, processed_count, total_count, last_cursor
        FROM pipeline_checkpoints
        WHERE project_id = ? AND pipeline_name = ?
        ORDER BY processed_count
        """,
        (project.id, "viral_pipeline"),
    ).fetchall()
    assert [row["stage"] for row in rows] == STAGES
    assert {row["status"] for row in rows} == {"succeeded"}
    assert [row["processed_count"] for row in rows] == list(range(1, len(STAGES) + 1))
    assert {row["total_count"] for row in rows} == {len(STAGES)}
    assert [row["last_cursor"] for row in rows] == STAGES


def test_viral_pipeline_resume_skips_succeeded_checkpoints_and_records_failed_stage(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo, project = _seed(tmp_path)
    original_observations = viral_pipeline.compute_trend_observations

    def fail_observations(*args, **kwargs):  # type: ignore[no-untyped-def]
        raise RuntimeError("forced observations failure")

    monkeypatch.setattr(viral_pipeline, "compute_trend_observations", fail_observations)
    with pytest.raises(RuntimeError, match="forced observations failure"):
        run_viral_pipeline(repo, project.id)

    failed_job = repo.list_jobs(project.id)[0]
    row = repo.connection.execute(
        """
        SELECT status, processed_count, total_count, last_cursor, metadata_json
        FROM pipeline_checkpoints
        WHERE project_id = ? AND pipeline_name = ? AND stage = ?
        """,
        (project.id, "viral_pipeline", "compute_observations"),
    ).fetchone()
    metadata = json.loads(row["metadata_json"])

    assert failed_job.status == "failed"
    assert row["status"] == "failed"
    assert row["processed_count"] == 2
    assert row["total_count"] == len(STAGES)
    assert row["last_cursor"] == "compute_observations:failed"
    assert metadata["job_id"] == failed_job.id
    assert metadata["error_type"] == "RuntimeError"
    assert metadata["error_message"] == "forced observations failure"
    assert metadata["failed_at"]

    def fail_if_called(*args, **kwargs):  # type: ignore[no-untyped-def]
        raise AssertionError("succeeded checkpoint was not skipped")

    monkeypatch.setattr(viral_pipeline, "compute_trend_observations", original_observations)
    monkeypatch.setattr(viral_pipeline, "extract_project_features", fail_if_called)
    monkeypatch.setattr(viral_pipeline, "generate_trend_candidates", fail_if_called)

    resumed = run_viral_pipeline(repo, project.id, resume_job_id=failed_job.id)
    resumed_job = repo.get_job(failed_job.id)

    assert resumed["job_id"] == failed_job.id
    assert resumed["result"]["report"]["report_id"]
    assert resumed_job is not None
    assert resumed_job.status == "succeeded"
    assert resumed_job.progress_current == len(STAGES)


def test_viral_pipeline_force_restart_ignores_succeeded_checkpoints(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo, project = _seed(tmp_path)
    first = run_viral_pipeline(repo, project.id)
    original_extract = viral_pipeline.extract_project_features
    calls = 0

    def wrapped_extract(*args, **kwargs):  # type: ignore[no-untyped-def]
        nonlocal calls
        calls += 1
        return original_extract(*args, **kwargs)

    monkeypatch.setattr(viral_pipeline, "extract_project_features", wrapped_extract)

    restarted = run_viral_pipeline(
        repo,
        project.id,
        resume_job_id=first["job_id"],
        force_restart=True,
    )

    assert restarted["job_id"] != first["job_id"]
    assert calls == 1
