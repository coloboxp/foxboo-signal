"""M15 viral intelligence pipeline orchestration."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from time import monotonic
from typing import Any

from foxboo_signal.analytics.candidates import generate_trend_candidates
from foxboo_signal.analytics.features import extract_project_features
from foxboo_signal.analytics.origins import trace_trend_origins
from foxboo_signal.analytics.propagation import build_propagation_graph
from foxboo_signal.analytics.trends import compute_trend_observations
from foxboo_signal.storage.models import Job
from foxboo_signal.storage.repositories import FoxBooRepository, now_iso
from foxboo_signal.strategy.reports import generate_viral_radar_report
from foxboo_signal.strategy.viral_scoring import score_viral_trends


STAGES = [
    "extract_features",
    "detect_candidates",
    "compute_observations",
    "trace_origins",
    "build_propagation_graph",
    "score_viral_trends",
    "generate_viral_report",
]


def run_viral_pipeline(
    repo: FoxBooRepository,
    project_id: str,
    *,
    bucket: str = "day",
    graph_export_path: str | Path | None = None,
    resume_job_id: str | None = None,
    force_restart: bool = False,
) -> dict[str, Any]:
    """Run, resume, or restart the full M15 viral intelligence pipeline."""
    project = repo.get_project(project_id)
    if not project:
        raise ValueError(f"Unknown project: {project_id}")
    input_data = {
        "bucket": bucket,
        "graph_export_path": str(graph_export_path) if graph_export_path else None,
        "resume_job_id": resume_job_id,
        "force_restart": force_restart,
    }
    resume_from_checkpoints = bool(resume_job_id and not force_restart)
    if resume_from_checkpoints:
        job = _resume_job(repo, project_id, resume_job_id)
        output: dict[str, Any] = dict(job.output)
        if job.status == "succeeded":
            return {"job_id": job.id, "project_id": project_id, "result": output}
        repo.update_job(
            job.id,
            status="running",
            progress_total=len(STAGES),
            eta_seconds=None,
            output_data=output | {"last_cursor": "viral_pipeline_resumed"},
            message="Viral pipeline resumed.",
        )
    else:
        job = repo.create_job(
            project_id=project_id,
            job_type="viral_pipeline",
            input_data=input_data,
            progress_total=len(STAGES),
            message="Viral pipeline queued.",
            resumable=True,
        )
        output = {}
    started = monotonic()
    stages: list[tuple[str, str, Callable[[], Any]]] = [
        ("extract_features", "features", lambda: extract_project_features(repo, project_id)),
        ("detect_candidates", "candidates", lambda: generate_trend_candidates(repo, project_id)),
        (
            "compute_observations",
            "observations",
            lambda: compute_trend_observations(repo, project_id, bucket=bucket),
        ),
        ("trace_origins", "origins", lambda: trace_trend_origins(repo, project_id)),
        (
            "build_propagation_graph",
            "propagation_graph",
            lambda: build_propagation_graph(repo, project_id, export_path=graph_export_path),
        ),
        ("score_viral_trends", "scores", lambda: score_viral_trends(repo, project_id)),
        ("generate_viral_report", "report", lambda: generate_viral_radar_report(repo, project_id)),
    ]
    try:
        for current, (stage, output_key, callback) in enumerate(stages, start=1):
            result = _stage(
                repo,
                project_id,
                job.id,
                started,
                current,
                stage,
                callback,
                resume_from_checkpoint=resume_from_checkpoints,
                existing_result=output.get(output_key),
            )
            output[output_key] = _stage_output(stage, result)
        output["last_cursor"] = "viral_pipeline_finished"
        repo.update_job(
            job.id,
            status="succeeded",
            progress_current=len(STAGES),
            progress_total=len(STAGES),
            eta_seconds=0,
            output_data=output,
            message="Viral pipeline finished.",
        )
        return {"job_id": job.id, "project_id": project_id, "result": output}
    except Exception as exc:
        repo.update_job(
            job.id,
            status="failed",
            eta_seconds=0,
            output_data=output | {"last_cursor": "viral_pipeline_failed"},
            error_message=str(exc),
            message="Viral pipeline failed.",
        )
        setattr(exc, "job_id", job.id)
        raise


def _stage(
    repo: FoxBooRepository,
    project_id: str,
    job_id: str,
    started: float,
    current: int,
    stage: str,
    callback: Callable[[], Any],
    *,
    resume_from_checkpoint: bool = False,
    existing_result: Any = None,
) -> Any:
    if resume_from_checkpoint:
        checkpoint = repo.get_pipeline_checkpoint(
            project_id=project_id,
            pipeline_name="viral_pipeline",
            stage=stage,
        )
        if checkpoint and checkpoint["status"] == "succeeded":
            _progress(
                repo,
                job_id,
                current=current,
                total=len(STAGES),
                started=started,
                message=f"{stage} skipped from checkpoint.",
            )
            return existing_result if existing_result is not None else checkpoint["metadata"]

    repo.upsert_pipeline_checkpoint(
        project_id=project_id,
        pipeline_name="viral_pipeline",
        stage=stage,
        status="running",
        processed_count=current - 1,
        total_count=len(STAGES),
        last_cursor=stage,
        metadata={"job_id": job_id},
    )
    _progress(repo, job_id, current=current - 1, total=len(STAGES), started=started, message=f"{stage} running.")
    try:
        result = callback()
    except Exception as exc:
        repo.upsert_pipeline_checkpoint(
            project_id=project_id,
            pipeline_name="viral_pipeline",
            stage=stage,
            status="failed",
            processed_count=current - 1,
            total_count=len(STAGES),
            last_cursor=f"{stage}:failed",
            metadata={
                "job_id": job_id,
                "error_type": exc.__class__.__name__,
                "error_message": str(exc),
                "failed_at": now_iso(),
            },
        )
        raise
    repo.upsert_pipeline_checkpoint(
        project_id=project_id,
        pipeline_name="viral_pipeline",
        stage=stage,
        status="succeeded",
        processed_count=current,
        total_count=len(STAGES),
        last_cursor=stage,
        metadata=_stage_metadata(stage, result),
    )
    _progress(repo, job_id, current=current, total=len(STAGES), started=started, message=f"{stage} finished.")
    return result


def _resume_job(repo: FoxBooRepository, project_id: str, resume_job_id: str) -> Job:
    job = repo.get_job(resume_job_id)
    if not job:
        raise ValueError(f"Unknown resume job: {resume_job_id}")
    if job.project_id != project_id:
        raise ValueError("resume_job_id belongs to another project")
    if job.job_type != "viral_pipeline":
        raise ValueError("resume_job_id is not a viral pipeline job")
    if not job.resumable:
        raise ValueError("resume_job_id is not resumable")
    return job


def _stage_output(stage: str, result: Any) -> Any:
    if stage == "generate_viral_report":
        if isinstance(result, dict):
            return {"report_id": result.get("report_id"), "title": result.get("title")}
        return {"report_id": result.id, "title": result.title}
    return result


def _stage_metadata(stage: str, result: Any) -> dict[str, Any]:
    if stage == "generate_viral_report":
        return {"report_id": result.id, "title": result.title}
    return result if isinstance(result, dict) else {}


def _progress(
    repo: FoxBooRepository,
    job_id: str,
    *,
    current: int,
    total: int,
    started: float,
    message: str,
) -> None:
    elapsed = max(monotonic() - started, 0.001)
    avg_step = elapsed / max(current, 1)
    eta = max(total - current, 0) * avg_step
    repo.update_job(
        job_id,
        status="running",
        progress_current=current,
        progress_total=total,
        eta_seconds=round(eta, 2),
        message=message,
        output_data={"last_cursor": message},
    )
