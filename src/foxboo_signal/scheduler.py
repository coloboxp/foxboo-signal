"""Local scheduler controls for repeat viral pipeline runs."""

from __future__ import annotations

import re
from collections.abc import Callable
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from foxboo_signal.mcp_security import default_export_path
from foxboo_signal.storage.models import ViralSchedule
from foxboo_signal.storage.repositories import FoxBooRepository, now_iso
from foxboo_signal.viral_pipeline import run_viral_pipeline

ALLOWED_BUCKETS = {"15m", "hour", "day"}
ALLOWED_GRAPH_TYPES = {"gexf", "none"}
SCHEDULE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,79}$")
DEFAULT_LEASE_SECONDS = 900


def create_viral_schedule(
    repo: FoxBooRepository,
    project_id: str,
    *,
    name: str,
    interval_seconds: int,
    bucket: str = "day",
    graph_type: str = "none",
    active: bool = True,
    next_run_at: str | None = None,
) -> ViralSchedule:
    """Create or update a resumable local schedule row."""
    if not repo.get_project(project_id):
        raise ValueError(f"Unknown project: {project_id}")
    _validate_schedule(name=name, interval_seconds=interval_seconds, bucket=bucket, graph_type=graph_type)
    return repo.upsert_viral_schedule(
        project_id=project_id,
        name=name,
        interval_seconds=interval_seconds,
        bucket=bucket,
        graph_type=graph_type,
        active=active,
        next_run_at=next_run_at or now_iso(),
        metadata={"runner": "manual_or_local_cron"},
    )


def run_due_viral_schedules(
    repo: FoxBooRepository,
    *,
    now: str | None = None,
    limit: int = 20,
    lease_seconds: int = DEFAULT_LEASE_SECONDS,
    graph_export_path_factory: Callable[[ViralSchedule], str | Path] | None = None,
) -> dict[str, Any]:
    """Run due schedules once.

    This is intentionally a tick function, not a daemon. Cron, launchd, or MCP
    can call it repeatedly, and each run remains job-backed and resumable.
    """
    timestamp = now or now_iso()
    due = repo.acquire_due_viral_schedules(now=timestamp, limit=limit, lease_seconds=lease_seconds)
    runs: list[dict[str, Any]] = []
    errors: list[dict[str, Any]] = []
    for schedule in due:
        try:
            graph_export_path = (
                None
                if schedule.graph_type == "none"
                else _schedule_graph_export_path(schedule, graph_export_path_factory)
            )
            result = run_viral_pipeline(
                repo,
                schedule.project_id,
                bucket=schedule.bucket,
                graph_export_path=graph_export_path,
                resume_job_id=_resume_job_id(repo, schedule),
            )
            next_run_at = _add_seconds(timestamp, schedule.interval_seconds)
            updated = repo.mark_viral_schedule_run(
                schedule.id,
                job_id=result["job_id"],
                last_run_at=timestamp,
                next_run_at=next_run_at,
            )
            runs.append(
                {
                    "schedule": updated.model_dump() if updated else schedule.model_dump(),
                    "job_id": result["job_id"],
                    "project_id": schedule.project_id,
                }
            )
        except Exception as exc:
            job_id = getattr(exc, "job_id", None)
            if isinstance(job_id, str):
                repo.mark_viral_schedule_job(schedule.id, job_id=job_id)
            errors.append(
                {
                    "schedule": schedule.model_dump(),
                    "job_id": job_id,
                    "project_id": schedule.project_id,
                    "error_type": exc.__class__.__name__,
                    "error_message": str(exc),
                }
            )
    return {"checked_at": timestamp, "due_count": len(due), "runs": runs, "errors": errors}


def _schedule_graph_export_path(
    schedule: ViralSchedule,
    factory: Callable[[ViralSchedule], str | Path] | None,
) -> str | Path:
    if factory:
        return factory(schedule)
    return default_export_path(f"graphs/{schedule.id}-viral.gexf")


def _validate_schedule(*, name: str, interval_seconds: int, bucket: str, graph_type: str) -> None:
    if not SCHEDULE_NAME_RE.fullmatch(name):
        raise ValueError("schedule name must be a safe slug of letters, numbers, dot, underscore, or dash")
    if interval_seconds < 60:
        raise ValueError("interval_seconds must be at least 60")
    if bucket not in ALLOWED_BUCKETS:
        raise ValueError("bucket must be one of: 15m, hour, day")
    if graph_type not in ALLOWED_GRAPH_TYPES:
        raise ValueError("graph_type must be 'gexf' or 'none'")


def _resume_job_id(repo: FoxBooRepository, schedule: ViralSchedule) -> str | None:
    if not schedule.last_job_id:
        return None
    job = repo.get_job(schedule.last_job_id)
    if not job or job.status != "failed":
        return None
    if job.job_type != "viral_pipeline" or job.project_id != schedule.project_id or not job.resumable:
        return None
    return job.id


def _add_seconds(timestamp: str, seconds: int) -> str:
    parsed = _parse_iso(timestamp)
    return (parsed + timedelta(seconds=seconds)).isoformat()


def _parse_iso(value: str) -> datetime:
    normalized = value.replace("Z", "+00:00")
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)
