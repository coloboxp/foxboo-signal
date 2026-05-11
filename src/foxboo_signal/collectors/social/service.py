"""Job-backed social source pull orchestration."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from time import monotonic
from typing import Any

from foxboo_signal.core.logging import redact_secrets
from foxboo_signal.mcp_security import validate_no_secret_like_tool_values, validate_tiktok_snapshot_payload
from foxboo_signal.normalize.text import clean_text, hash_author
from foxboo_signal.normalize.url import canonicalize_url
from foxboo_signal.sources.registry import test_source_connection
from foxboo_signal.sources.secrets import load_local_env
from foxboo_signal.storage.repositories import FoxBooRepository

from .clients import decode_social_cursor, fetch_social_items
from .models import SocialFetchResult, SocialItem, SocialPullRequest, SocialPullResult

FetchSocialItems = Callable[[SocialPullRequest, dict[str, str]], SocialFetchResult]

SOURCE_ALIASES = {
    "instagram_graph": "instagram",
    "instagram_hashtag": "instagram",
    "facebook_graph": "facebook",
    "tiktok_research": "tiktok",
    "twitter": "x",
    "twitter/x": "x",
}

REGISTRY_ALIASES = {
    **SOURCE_ALIASES,
    "meta_content_library": "facebook",
    "youtube_comments": "youtube",
}

SOURCE_REQUIRED_FEATURE_KEYS = {
    "facebook": "FOXBOO_SIGNAL_ENABLE_FACEBOOK_GRAPH",
    "google_trends": "FOXBOO_SIGNAL_ENABLE_GOOGLE_TRENDS",
    "instagram": "FOXBOO_SIGNAL_ENABLE_INSTAGRAM_GRAPH",
    "reddit": "FOXBOO_SIGNAL_ENABLE_REDDIT",
    "tiktok": "FOXBOO_SIGNAL_ENABLE_TIKTOK_RESEARCH",
    "x": "FOXBOO_SIGNAL_ENABLE_X_API",
    "youtube": "FOXBOO_SIGNAL_ENABLE_YOUTUBE",
    "youtube_comments": "FOXBOO_SIGNAL_ENABLE_YOUTUBE",
}


def pull_social_source(
    repo: FoxBooRepository,
    request: SocialPullRequest,
    *,
    env: dict[str, str] | None = None,
    fetcher: FetchSocialItems = fetch_social_items,
) -> dict[str, Any]:
    """Run a bounded, resumable source pull and store all created items."""
    project = repo.get_project(request.project_id)
    if not project:
        raise ValueError(f"Unknown project: {request.project_id}")
    request = request.model_copy(update={"source": _normalize_source(request.source)})
    safe_input = _safe_job_input(request)
    validation_error = _pull_validation_error(request)
    job = repo.create_job(
        project_id=request.project_id,
        job_type=f"collect:{request.source}",
        input_data=safe_input,
        progress_total=max(request.max_results, 1),
        message=f"{request.source} pull queued.",
        resumable=True,
    )
    started = monotonic()
    runtime_env = load_local_env() if env is None else env
    try:
        if validation_error:
            result = SocialPullResult(
                job_id=job.id,
                project_id=request.project_id,
                source=request.source,
                errors=[validation_error],
            )
            repo.update_job(
                job.id,
                status="failed",
                progress_current=0,
                eta_seconds=0,
                output_data=_safe_pull_output(result, last_cursor=None),
                error_message=validation_error,
                message=f"{request.source} pull input was rejected.",
            )
            return _envelope(result, ok=False)

        if request.source == "meta_content_library":
            result = SocialPullResult(
                job_id=job.id,
                project_id=request.project_id,
                source=request.source,
                warnings=[
                    "Meta Content Library is registered for MCP and docs, but the live endpoint "
                    "adapter is not implemented yet."
                ],
            )
            repo.update_job(
                job.id,
                status="failed",
                progress_current=0,
                eta_seconds=0,
                output_data=_safe_pull_output(result, last_cursor=None),
                error_message="Meta Content Library adapter is not implemented.",
                message="meta_content_library pull is not implemented.",
            )
            return _envelope(result, ok=False)

        readiness = test_source_connection(_registry_source(request.source), environ=runtime_env)
        warnings = list(readiness.get("warnings") or [])
        feature_warning = _feature_flag_warning(request.source, runtime_env)
        if feature_warning:
            warnings.append(feature_warning)
        if not _ready_for_live_pull(request.source, readiness, runtime_env):
            result = SocialPullResult(
                job_id=job.id,
                project_id=request.project_id,
                source=request.source,
                warnings=warnings or [f"{request.source} is not configured for live pulls."],
            )
            repo.update_job(
                job.id,
                status="failed",
                progress_current=0,
                eta_seconds=0,
                output_data=_safe_pull_output(result, last_cursor=None),
                error_message="Source is not configured.",
                message=f"{request.source} pull is not configured.",
            )
            return _envelope(result, ok=False)

        repo.update_job(
            job.id,
            status="running",
            progress_current=0,
            progress_total=max(request.max_results, 1),
            eta_seconds=_eta(started, 0, max(request.max_results, 1)),
            message=f"Fetching {request.source} data.",
            output_data=_resume_fields(request.source, request.cursor, prefix="input"),
        )
        fetched = fetcher(request, runtime_env)
        result = _store_items(repo, request, fetched.items, job_id=job.id, started=started)
        result.warnings.extend(warnings)
        result.warnings.extend(fetched.warnings)
        result.next_cursor = fetched.next_cursor
        snapshot = repo.insert_source_snapshot(
            project_id=request.project_id,
            source_id=_source_id(repo, request.project_id, request.source),
            source_name=request.source,
            platform=request.source,
            snapshot_type="social_api_pull",
            window_start=request.since,
            window_end=request.until,
            item_count=result.content_items_created,
            cursor=result.next_cursor,
            metadata={"query": request.query, "source": request.source, "job_id": job.id},
        )
        repo.update_job(
            job.id,
            status="succeeded",
            progress_current=max(result.fetched, result.content_items_created),
            progress_total=max(request.max_results, result.fetched, 1),
            eta_seconds=0,
            output_data=_safe_pull_output(result, last_cursor=result.next_cursor) | {"snapshot_id": snapshot.id},
            message=f"{request.source} pull finished.",
        )
        return _envelope(result, ok=True) | {"snapshot_id": snapshot.id}
    except Exception as exc:
        message = redact_secrets(str(exc))
        result = SocialPullResult(
            job_id=job.id,
            project_id=request.project_id,
            source=request.source,
            errors=[message],
        )
        repo.update_job(
            job.id,
            status="failed",
            eta_seconds=0,
            output_data=_safe_pull_output(result, last_cursor="failed"),
            error_message=message,
            message=f"{request.source} pull failed.",
        )
        return _envelope(result, ok=False)


def _store_items(
    repo: FoxBooRepository,
    request: SocialPullRequest,
    items: list[SocialItem],
    *,
    job_id: str,
    started: float,
) -> SocialPullResult:
    source = repo.get_or_create_source(
        request.project_id,
        request.source,
        source_type="social_api",
        compliance_notes="Official or approved API pull. No passwords, cookies, browser sessions, or scraping.",
    )
    existing_external, existing_urls = _existing_identities(repo, request.project_id, request.source)
    result = SocialPullResult(
        job_id=job_id,
        project_id=request.project_id,
        source=request.source,
        fetched=len(items),
    )
    total = max(len(items), 1)
    for index, item in enumerate(items, start=1):
        text = clean_text(item.text)
        if not text:
            result.skipped_existing += 1
            continue
        canonical = canonicalize_url(item.url)
        if item.external_id and item.external_id in existing_external:
            result.skipped_existing += 1
            continue
        if canonical and canonical in existing_urls:
            result.skipped_existing += 1
            continue
        raw = repo.insert_raw_item(
            project_id=request.project_id,
            source_id=source.id,
            external_id=item.external_id,
            url=item.url,
            raw_text=text,
            raw_json=_strip_empty(item.raw),
            metadata={"collector": request.source, "job_id": job_id, "metadata": _strip_empty(item.metadata)},
        )
        result.raw_items_created += 1
        repo.insert_content_item(
            project_id=request.project_id,
            source_id=source.id,
            raw_item_id=raw.id,
            url=item.url,
            canonical_url=canonical,
            title=item.title,
            body_text=text,
            platform=item.platform,
            content_type=item.content_type,
            published_at=item.published_at,
            author_hash=hash_author(item.author, salt=request.project_id),
            author_public_label=item.author,
            engagement=_strip_empty(item.engagement),
            metadata={
                "collector": request.source,
                "external_id": item.external_id,
                "job_id": job_id,
                **_strip_empty(item.metadata),
            },
        )
        result.content_items_created += 1
        if item.external_id:
            existing_external.add(item.external_id)
        if canonical:
            existing_urls.add(canonical)
        repo.update_job(
            job_id,
            status="running",
            progress_current=index,
            progress_total=total,
            eta_seconds=_eta(started, index, total),
            message=f"Stored {index}/{total} {request.source} items.",
            output_data=_cursor_fields(item.external_id or canonical or str(index)),
        )
    return result


def _existing_identities(
    repo: FoxBooRepository,
    project_id: str,
    source_name: str,
) -> tuple[set[str], set[str]]:
    external_ids: set[str] = set()
    urls: set[str] = set()
    for item in repo.list_content_items(project_id):
        if item.metadata.get("collector") != source_name:
            continue
        if item.metadata.get("external_id"):
            external_ids.add(str(item.metadata["external_id"]))
        canonical = canonicalize_url(item.canonical_url or item.url)
        if canonical:
            urls.add(canonical)
    return external_ids, urls


def _source_id(repo: FoxBooRepository, project_id: str, source_name: str) -> str | None:
    for source in repo.list_sources(project_id):
        if source.name == source_name:
            return source.id
    return None


def _safe_job_input(request: SocialPullRequest) -> dict[str, Any]:
    return {
        "project_id": request.project_id,
        "source": request.source,
        "query": _safe_job_value(request.query),
        "max_results": request.max_results,
        "since": _safe_job_value(request.since),
        "until": _safe_job_value(request.until),
        **_resume_fields(request.source, request.cursor, prefix="input"),
        "source_params": {
            key: _safe_job_value(value)
            for key, value in request.source_params.items()
            if not _sensitive_key(key) and not _cursorish_key(key)
        },
    }


def _pull_validation_error(request: SocialPullRequest) -> str | None:
    try:
        validate_no_secret_like_tool_values(
            {
                "query": request.query,
                "cursor": request.cursor,
                "since": request.since,
                "until": request.until,
            }
        )
        validate_tiktok_snapshot_payload({"source_params": request.source_params})
    except ValueError as exc:
        return redact_secrets(str(exc)).replace("MCP payload", "Source pull input")
    return None


def _safe_job_value(value: Any) -> Any:
    if isinstance(value, str):
        try:
            validate_no_secret_like_tool_values({"value": value})
        except ValueError:
            return "[REDACTED]"
        return redact_secrets(value)
    if isinstance(value, list):
        return [_safe_job_value(item) for item in value]
    if isinstance(value, dict):
        return {
            key: "[REDACTED]" if _sensitive_key(str(key)) else _safe_job_value(item)
            for key, item in value.items()
        }
    return value


def _sensitive_key(key: str) -> bool:
    normalized = key.lower().replace("-", "_")
    return any(part in normalized for part in {"token", "secret", "password", "cookie", "session", "api_key"})


def _cursorish_key(key: str) -> bool:
    normalized = key.lower().replace("-", "_")
    return normalized in {"cursor", "next_cursor", "next_token", "page_token", "pagetoken", "search_id"}


def _normalize_source(source: str) -> str:
    normalized = source.strip().lower().replace(" ", "_").replace("-", "_")
    return SOURCE_ALIASES.get(normalized, normalized)


def _registry_source(source: str) -> str:
    return REGISTRY_ALIASES.get(source, source)


def _ready_for_live_pull(source: str, readiness: dict[str, Any], env: dict[str, str]) -> bool:
    feature_key = SOURCE_REQUIRED_FEATURE_KEYS.get(source)
    if feature_key and not _truthy(env.get(feature_key)):
        return False
    if source == "google_trends":
        return readiness["status"] in {"configured", "configured_pending_enable"}
    return readiness["status"] == "configured"


def _feature_flag_warning(source: str, env: dict[str, str]) -> str | None:
    feature_key = SOURCE_REQUIRED_FEATURE_KEYS.get(source)
    if feature_key and not _truthy(env.get(feature_key)):
        return f"Enable {feature_key} before live pulls."
    return None


def _truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}


def _eta(started: float, current: int, total: int) -> float:
    if current <= 0:
        return 0
    elapsed = max(monotonic() - started, 0.001)
    return round(max(total - current, 0) * (elapsed / current), 2)


def _strip_empty(values: dict[str, Any]) -> dict[str, Any]:
    return {
        key: value
        for key, value in values.items()
        if value is not None and value != "" and value != [] and value != {}
    }


def _envelope(result: SocialPullResult, *, ok: bool) -> dict[str, Any]:
    return {
        "ok": ok,
        "job_id": result.job_id,
        "project_id": result.project_id,
        "warnings": result.warnings,
        "errors": result.errors,
        "result": _safe_pull_output(result, exclude_job_cursor=True),
    }


def _safe_pull_output(
    result: SocialPullResult,
    *,
    last_cursor: str | None = None,
    exclude_job_cursor: bool = False,
) -> dict[str, Any]:
    payload = result.model_dump(exclude={"warnings", "errors"})
    cursor = payload.pop("next_cursor", None)
    payload.update(_resume_fields(result.source, cursor, next_cursor=True))
    if not exclude_job_cursor:
        payload["last_cursor"] = _resume_fields(result.source, last_cursor)
    return payload


def _cursor_fields(cursor: str | None, *, prefix: str = "") -> dict[str, Any]:
    label = f"{prefix}_" if prefix else ""
    return {
        f"{label}has_cursor": bool(cursor),
        f"{label}cursor_fingerprint": _fingerprint(cursor),
    }


def _resume_fields(
    source: str,
    cursor: str | None,
    *,
    prefix: str = "",
    next_cursor: bool = False,
) -> dict[str, Any]:
    label = f"{prefix}_" if prefix else ""
    decoded = _decode_resume(source, cursor)
    cursor_value = _resume_cursor_value(source, cursor, decoded)
    if next_cursor:
        fields = {
            "has_next_cursor": bool(cursor_value),
            "cursor_fingerprint": _fingerprint(cursor_value),
        }
    else:
        fields = {
            f"{label}has_cursor": bool(cursor_value),
            f"{label}cursor_fingerprint": _fingerprint(cursor_value),
        }
    normalized = _normalize_source(source)
    if normalized in {"youtube", "youtube_comments"}:
        page_token = decoded.get("page_token") or (_legacy_resume_value(cursor) if cursor else None)
        fields[f"{label}has_page_token"] = bool(page_token)
        fields[f"{label}page_token_fingerprint"] = _fingerprint(page_token)
    elif normalized == "tiktok":
        tiktok_cursor = decoded.get("cursor") or (_legacy_resume_value(cursor) if cursor else None)
        search_id = decoded.get("search_id")
        fields[f"{label}has_tiktok_cursor"] = bool(tiktok_cursor)
        fields[f"{label}tiktok_cursor_fingerprint"] = _fingerprint(tiktok_cursor)
        fields[f"{label}has_tiktok_search_id"] = bool(search_id)
        fields[f"{label}tiktok_search_id_fingerprint"] = _fingerprint(search_id)
        if "has_more" in decoded:
            fields[f"{label}tiktok_has_more"] = bool(decoded["has_more"])
    return fields


def _decode_resume(source: str, cursor: str | None) -> dict[str, Any]:
    try:
        return decode_social_cursor(_normalize_source(source), cursor)
    except ValueError:
        return {"cursor": _legacy_resume_value(cursor)}


def _resume_cursor_value(source: str, cursor: str | None, decoded: dict[str, Any]) -> str | None:
    normalized = _normalize_source(source)
    if normalized in {"youtube", "youtube_comments"}:
        value = decoded.get("page_token")
    elif normalized == "tiktok":
        value = decoded.get("cursor")
    else:
        value = decoded.get("cursor")
    return str(value) if value not in (None, "") else _legacy_resume_value(cursor)


def _legacy_resume_value(cursor: str | None) -> str | None:
    if not cursor or cursor.startswith("foxboo-social-cursor:v1:"):
        return None
    return cursor


def _fingerprint(value: str | None) -> str | None:
    if not value:
        return None
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:12]
