"""Application services used by CLI and MCP tools."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any
from time import monotonic

from foxboo_signal.analytics import (
    build_social_graph,
    cluster_topics,
    extract_insights,
    validate_insight_evidence,
)
from foxboo_signal.core.logging import redact_secrets
from foxboo_signal.embeddings import embed_project
from foxboo_signal.normalize.service import normalize_project
from foxboo_signal.storage.db import connect, init_db
from foxboo_signal.storage.repositories import FoxBooRepository
from foxboo_signal.strategy.reports import generate_niche_report
from foxboo_signal.strategy.scoring import score_opportunities


def open_repository(db_path: str | Path | None = None) -> FoxBooRepository:
    connection = connect(db_path)
    init_db(connection)
    return FoxBooRepository(connection)


def project_status(repo: FoxBooRepository, project_id: str) -> dict[str, Any]:
    project = repo.get_project(project_id)
    if not project:
        raise ValueError(f"Unknown project: {project_id}")
    return {
        "project": project.model_dump(),
        "counts": repo.project_counts(project_id),
        "recent_jobs": [_safe_job_dump(job.model_dump()) for job in repo.list_jobs(project_id, limit=5)],
    }


def _safe_job_dump(value: Any) -> Any:
    if isinstance(value, dict):
        return {
            key: _cursor_status(item)
            if _cursor_status_key(str(key))
            else "[REDACTED]"
            if _sensitive_status_key(str(key))
            else _safe_job_dump(item)
            for key, item in value.items()
        }
    if isinstance(value, list):
        return [_safe_job_dump(item) for item in value]
    if isinstance(value, str):
        return redact_secrets(value)
    return value


def _sensitive_status_key(key: str) -> bool:
    normalized = key.lower().replace("-", "_")
    return any(
        part in normalized
        for part in {"api_key", "apikey", "authorization", "bearer", "cookie", "password", "secret", "session", "token"}
    )


def _cursor_status_key(key: str) -> bool:
    return "cursor" in key.lower().replace("-", "_")


def _cursor_status(value: Any) -> dict[str, Any]:
    if value in (None, "", [], {}):
        return {"present": False}
    text = str(value)
    return {"present": True, "fingerprint": hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]}


def run_analysis(
    repo: FoxBooRepository,
    project_id: str,
    *,
    graph_export_path: str | Path | None = None,
) -> dict[str, Any]:
    project = repo.get_project(project_id)
    if not project:
        raise ValueError(f"Unknown project: {project_id}")
    total_steps = 6
    job = repo.create_job(
        project_id=project_id,
        job_type="analyze",
        input_data={"graph_export_path": str(graph_export_path) if graph_export_path else None},
        progress_total=total_steps,
        message="Analysis queued.",
    )
    started = monotonic()
    try:
        _progress(repo, job.id, current=0, total=total_steps, started=started, message="Clearing old analysis outputs.")
        repo.clear_analysis_outputs(project_id)

        normalized = normalize_project(repo, project_id)
        _progress(repo, job.id, current=1, total=total_steps, started=started, message="Normalized source content.")

        insights = extract_insights(repo, project_id)
        allowed_item_ids = {item.id for item in repo.list_content_items(project_id)}
        validate_insight_evidence(insights, allowed_item_ids)
        _progress(
            repo,
            job.id,
            current=2,
            total=total_steps,
            started=started,
            message="Extracted evidence-backed insights.",
        )

        embeddings = embed_project(repo, project_id)
        _progress(repo, job.id, current=3, total=total_steps, started=started, message="Cached local embeddings.")

        topics = cluster_topics(repo, project_id)
        _progress(repo, job.id, current=4, total=total_steps, started=started, message="Clustered deterministic topics.")

        graph = build_social_graph(repo, project_id, export_path=graph_export_path)
        _progress(repo, job.id, current=5, total=total_steps, started=started, message="Built graph summary.")

        scores = score_opportunities(repo, project_id)
        output = {
            "normalized": normalized,
            "insights": len(insights),
            "embeddings": len(embeddings),
            "topics": len(topics),
            "graph": graph,
            "scores": len(scores),
            "last_cursor": "scores",
        }
        repo.update_job(
            job.id,
            status="succeeded",
            progress_current=total_steps,
            eta_seconds=0,
            output_data=output,
            message="Analysis finished.",
        )
        return {"job_id": job.id, "project_id": project_id, "result": output}
    except Exception as exc:
        repo.update_job(
            job.id,
            status="failed",
            output_data={"last_cursor": "analysis_failed"},
            error_message=str(exc),
            message="Analysis failed.",
        )
        raise


def run_niche_report(
    repo: FoxBooRepository,
    project_id: str,
    *,
    output_path: str | Path | None = None,
) -> dict[str, Any]:
    job = repo.create_job(
        project_id=project_id,
        job_type="report:niche",
        input_data={"output_path": str(output_path) if output_path else None},
        progress_total=2,
        message="Report queued.",
    )
    started = monotonic()
    try:
        _progress(repo, job.id, current=1, total=2, started=started, message="Rendering report.")
        report = generate_niche_report(repo, project_id)
        written = None
        if output_path:
            path = Path(output_path)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(report.markdown, encoding="utf-8")
            written = str(path)
        output = {"report_id": report.id, "title": report.title, "output_path": written}
        repo.update_job(
            job.id,
            status="succeeded",
            progress_current=2,
            eta_seconds=0,
            output_data=output,
            message="Report finished.",
        )
        return {"job_id": job.id, "project_id": project_id, "result": output}
    except Exception as exc:
        repo.update_job(
            job.id,
            status="failed",
            output_data={"last_cursor": "report_failed"},
            error_message=str(exc),
            message="Report failed.",
        )
        raise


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
