"""Job-backed paid provider collection service."""

from __future__ import annotations

import hashlib
from collections.abc import Callable
from time import monotonic
from typing import Any

from foxboo_signal.collectors.social.models import SocialFetchResult, SocialItem, SocialPullResult
from foxboo_signal.core.logging import redact_secrets
from foxboo_signal.mcp_security import validate_no_secret_like_tool_values
from foxboo_signal.normalize.text import clean_text, hash_author
from foxboo_signal.normalize.url import canonicalize_url
from foxboo_signal.sources.secrets import load_local_env
from foxboo_signal.storage.repositories import FoxBooRepository

from .adapters import decode_provider_cursor, fetch_provider_items, normalize_provider_name, provider_connection_rows
from .models import ProviderPullRequest

FetchProviderItems = Callable[[ProviderPullRequest, dict[str, str]], SocialFetchResult]


def collect_provider_signals(
    repo: FoxBooRepository,
    request: ProviderPullRequest,
    *,
    env: dict[str, str] | None = None,
    fetcher: FetchProviderItems = fetch_provider_items,
) -> dict[str, Any]:
    """Collect one bounded provider search into raw/content items and a snapshot."""
    project = repo.get_project(request.project_id)
    if not project:
        raise ValueError(f"Unknown project: {request.project_id}")
    provider = normalize_provider_name(request.provider)
    request = request.model_copy(update={"provider": provider})
    validation_error = _provider_validation_error(request)
    runtime_env = load_local_env() if env is None else env
    readiness = _provider_readiness(provider, runtime_env)
    warnings = list(readiness.get("warnings") or [])
    job = repo.create_job(
        project_id=request.project_id,
        job_type=f"provider:{provider}",
        input_data=_safe_job_input(request),
        progress_total=max(request.max_results, 1),
        message=f"{provider} provider pull queued.",
        resumable=True,
    )
    started = monotonic()
    try:
        if validation_error:
            result = SocialPullResult(
                job_id=job.id,
                project_id=request.project_id,
                source=provider,
                warnings=warnings,
                errors=[validation_error],
            )
            repo.update_job(
                job.id,
                status="failed",
                eta_seconds=0,
                output_data=_safe_pull_output(result, last_cursor=None),
                error_message=validation_error,
                message=f"{provider} provider pull input was rejected.",
            )
            return _envelope(result, ok=False)
        if readiness["status"] != "configured":
            result = SocialPullResult(
                job_id=job.id,
                project_id=request.project_id,
                source=provider,
                warnings=warnings or [f"{provider} provider adapter is not configured."],
            )
            repo.update_job(
                job.id,
                status="failed",
                eta_seconds=0,
                output_data=_safe_pull_output(result, last_cursor=None),
                error_message="Provider adapter is not configured.",
                message=f"{provider} provider pull is not configured.",
            )
            return _envelope(result, ok=False)

        repo.update_job(
            job.id,
            status="running",
            progress_current=0,
            progress_total=max(request.max_results, 1),
            eta_seconds=_eta(started, 0, max(request.max_results, 1)),
            output_data=_provider_resume_fields(request.provider, request.cursor, prefix="input"),
            message=f"Fetching {provider} provider data.",
        )
        fetched = fetcher(request, runtime_env)
        result, source_id = _store_provider_items(repo, request, fetched.items, job_id=job.id, started=started)
        result.next_cursor = fetched.next_cursor
        result.warnings.extend(warnings)
        result.warnings.extend(fetched.warnings)
        snapshot = repo.insert_source_snapshot(
            project_id=request.project_id,
            source_id=source_id,
            source_name=provider,
            platform=provider,
            snapshot_type="provider_search",
            window_start=request.since,
            window_end=request.until,
            item_count=result.content_items_created,
            cursor=result.next_cursor,
            metadata={"query": request.query, "provider": provider, "job_id": job.id},
        )
        output = _safe_pull_output(result, last_cursor=result.next_cursor) | {"snapshot_id": snapshot.id}
        repo.update_job(
            job.id,
            status="succeeded",
            progress_current=max(result.fetched, result.content_items_created),
            progress_total=max(request.max_results, result.fetched, 1),
            eta_seconds=0,
            output_data=output,
            message=f"{provider} provider pull finished.",
        )
        return _envelope(result, ok=True) | {"snapshot_id": snapshot.id}
    except Exception as exc:
        message = redact_secrets(str(exc))
        result = SocialPullResult(
            job_id=job.id,
            project_id=request.project_id,
            source=provider,
            warnings=warnings,
            errors=[message],
        )
        repo.update_job(
            job.id,
            status="failed",
            eta_seconds=0,
            output_data=_safe_pull_output(result, last_cursor="failed"),
            error_message=message,
            message=f"{provider} provider pull failed.",
        )
        return _envelope(result, ok=False)


def _store_provider_items(
    repo: FoxBooRepository,
    request: ProviderPullRequest,
    items: list[SocialItem],
    *,
    job_id: str,
    started: float,
) -> tuple[SocialPullResult, str]:
    source = repo.get_or_create_source(
        request.project_id,
        f"provider:{request.provider}",
        source_type="provider_api",
        compliance_notes=(
            "Paid provider API pull. Credentials stay in local env. Raw terms and platform "
            "redaction rules remain provider-contract dependent."
        ),
    )
    existing_external, existing_urls = _existing_identities(repo, request.project_id, request.provider)
    result = SocialPullResult(
        job_id=job_id,
        project_id=request.project_id,
        source=request.provider,
        fetched=len(items),
    )
    total = max(len(items), 1)
    for index, item in enumerate(items, start=1):
        text = clean_text(item.text)
        if not text:
            result.skipped_existing += 1
            continue
        canonical = canonicalize_url(item.url)
        identity = f"{request.provider}:{item.external_id}" if item.external_id else None
        if identity and identity in existing_external:
            result.skipped_existing += 1
            continue
        if canonical and canonical in existing_urls:
            result.skipped_existing += 1
            continue
        raw = repo.insert_raw_item(
            project_id=request.project_id,
            source_id=source.id,
            external_id=identity or item.external_id,
            url=item.url,
            raw_text=text,
            raw_json=_strip_empty(item.raw),
            metadata={
                "collector": request.provider,
                "collector_type": "provider_api",
                "job_id": job_id,
                "metadata": _strip_empty(item.metadata),
            },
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
                "collector": request.provider,
                "collector_type": "provider_api",
                "provider": request.provider,
                "external_id": item.external_id,
                "job_id": job_id,
                **_strip_empty(item.metadata),
            },
        )
        result.content_items_created += 1
        if identity:
            existing_external.add(identity)
        if canonical:
            existing_urls.add(canonical)
        repo.update_job(
            job_id,
            status="running",
            progress_current=index,
            progress_total=total,
            eta_seconds=_eta(started, index, total),
            message=f"Stored {index}/{total} {request.provider} provider items.",
            output_data=_cursor_fields(item.external_id or canonical or str(index)),
        )
    return result, source.id


def _provider_readiness(provider: str, env: dict[str, str]) -> dict[str, Any]:
    matches = [row for row in provider_connection_rows(env) if row["provider_id"] == provider]
    if not matches:
        raise ValueError(f"Unsupported provider adapter: {provider}")
    row = matches[0]
    warnings: list[str] = []
    if row["missing_keys"]:
        warnings.append(f"Missing required keys: {', '.join(row['missing_keys'])}")
    if not row["enabled"]:
        warnings.append(f"Enable {row['feature_key']} before live provider pulls.")
    return row | {"warnings": warnings}


def _existing_identities(
    repo: FoxBooRepository,
    project_id: str,
    provider: str,
) -> tuple[set[str], set[str]]:
    external_ids: set[str] = set()
    urls: set[str] = set()
    for item in repo.list_content_items(project_id):
        if item.metadata.get("collector") != provider:
            continue
        if item.metadata.get("external_id"):
            external_ids.add(f"{provider}:{item.metadata['external_id']}")
        canonical = canonicalize_url(item.canonical_url or item.url)
        if canonical:
            urls.add(canonical)
    return external_ids, urls


def _provider_validation_error(request: ProviderPullRequest) -> str | None:
    try:
        validate_no_secret_like_tool_values(
            {
                "query": request.query,
                "cursor": request.cursor,
                "since": request.since,
                "until": request.until,
                "provider_params": request.provider_params,
            }
        )
    except ValueError as exc:
        return redact_secrets(str(exc)).replace("MCP payload", "Provider pull input")
    return None


def _safe_job_input(request: ProviderPullRequest) -> dict[str, Any]:
    return {
        "project_id": request.project_id,
        "provider": request.provider,
        "query": _safe_value(request.query),
        "max_results": request.max_results,
        "since": _safe_value(request.since),
        "until": _safe_value(request.until),
        **_provider_resume_fields(request.provider, request.cursor, prefix="input"),
        "provider_params": {
            key: _safe_value(value)
            for key, value in request.provider_params.items()
            if not _sensitive_key(str(key)) and not _cursorish_key(str(key))
        },
    }


def _safe_value(value: Any) -> Any:
    if isinstance(value, str):
        try:
            validate_no_secret_like_tool_values({"value": value})
        except ValueError:
            return "[REDACTED]"
        return redact_secrets(value)
    if isinstance(value, list):
        return [_safe_value(item) for item in value]
    if isinstance(value, dict):
        return {
            key: "[REDACTED]" if _sensitive_key(str(key)) else _safe_value(item)
            for key, item in value.items()
        }
    return value


def _sensitive_key(key: str) -> bool:
    normalized = key.lower().replace("-", "_")
    return any(part in normalized for part in {"token", "secret", "password", "cookie", "session", "api_key"})


def _cursorish_key(key: str) -> bool:
    normalized = key.lower().replace("-", "_")
    return normalized in {"cursor", "next_cursor", "next_token", "page_token", "pagetoken", "search_id"}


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
    payload.update(_provider_resume_fields(result.source, cursor, next_cursor=True))
    if not exclude_job_cursor:
        payload["last_cursor"] = _provider_resume_fields(result.source, last_cursor)
    return payload


def _cursor_fields(cursor: str | None, *, prefix: str = "") -> dict[str, Any]:
    label = f"{prefix}_" if prefix else ""
    return {
        f"{label}has_cursor": bool(cursor),
        f"{label}cursor_fingerprint": _fingerprint(cursor),
    }


def _provider_resume_fields(
    provider: str,
    cursor: str | None,
    *,
    prefix: str = "",
    next_cursor: bool = False,
) -> dict[str, Any]:
    label = f"{prefix}_" if prefix else ""
    decoded = _decode_provider_resume(provider, cursor)
    cursor_value = _provider_cursor_value(cursor, decoded)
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
    if "page" in decoded:
        fields[f"{label}provider_cursor_page"] = decoded["page"]
    if "offset" in decoded:
        fields[f"{label}provider_cursor_offset"] = decoded["offset"]
    return fields


def _decode_provider_resume(provider: str, cursor: str | None) -> dict[str, Any]:
    try:
        return decode_provider_cursor(normalize_provider_name(provider), cursor)
    except ValueError:
        return {"cursor": _legacy_cursor_value(cursor)}


def _provider_cursor_value(cursor: str | None, decoded: dict[str, Any]) -> str | None:
    for key in ("cursor", "next", "page", "offset"):
        value = decoded.get(key)
        if value not in (None, ""):
            return str(value)
    return _legacy_cursor_value(cursor)


def _legacy_cursor_value(cursor: str | None) -> str | None:
    if not cursor or cursor.startswith("foxboo-provider-cursor:v1:"):
        return None
    return cursor


def _fingerprint(value: str | None) -> str | None:
    if not value:
        return None
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:12]
