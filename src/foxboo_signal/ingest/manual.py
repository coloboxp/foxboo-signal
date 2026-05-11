"""Manual CSV, JSON, Markdown, and URL-list importers."""

from __future__ import annotations

import csv
import hashlib
import json
import sqlite3
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field

from foxboo_signal.normalize.text import clean_text, hash_author
from foxboo_signal.normalize.url import canonicalize_url
from foxboo_signal.storage.repositories import FoxBooRepository

TEXT_ALIASES = ("text", "body", "content", "review", "comment", "description")
FEATURE_METADATA_KEYS = {
    "caption",
    "country",
    "duration_seconds",
    "effect_ids",
    "external_id",
    "format",
    "hashtag_info_list",
    "hashtag_names",
    "hashtags",
    "language",
    "latitude",
    "location",
    "location_country",
    "location_name",
    "longitude",
    "media_type",
    "mentions",
    "music_id",
    "parent_external_id",
    "playlist_id",
    "quote_of",
    "region_code",
    "reply_to",
    "repost_of",
    "share_url",
    "sound_id",
    "sound_name",
    "stitch_of",
    "duet_of",
    "tags",
    "thumbnail_url",
    "video_duration",
    "video_mention_list",
}


class ImportErrorDetail(BaseModel):
    row_number: int | None = None
    message: str
    raw: dict[str, Any] | None = None


class ImportResult(BaseModel):
    raw_items_created: int = 0
    content_items_created: int = 0
    skipped_existing: int = 0
    errors: list[ImportErrorDetail] = Field(default_factory=list)


def import_csv(
    repo: FoxBooRepository,
    project_id: str,
    path: str | Path,
    *,
    source_name: str | None = None,
    mapping: dict[str, str] | None = None,
) -> ImportResult:
    source = repo.get_or_create_source(project_id, source_name or Path(path).stem, source_type="manual_csv")
    result = ImportResult()
    with Path(path).open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        with repo.transaction():
            for row_number, row in enumerate(reader, start=2):
                _import_row(repo, project_id, source.id, row, result, row_number=row_number, mapping=mapping)
    return result


def import_json(
    repo: FoxBooRepository,
    project_id: str,
    path: str | Path,
    *,
    source_name: str | None = None,
    mapping: dict[str, str] | None = None,
) -> ImportResult:
    source = repo.get_or_create_source(project_id, source_name or Path(path).stem, source_type="manual_json")
    loaded = json.loads(Path(path).read_text(encoding="utf-8"))
    rows = loaded if isinstance(loaded, list) else [loaded]
    result = ImportResult()
    with repo.transaction():
        for row_number, row in enumerate(rows, start=1):
            if not isinstance(row, dict):
                result.errors.append(ImportErrorDetail(row_number=row_number, message="JSON row is not an object"))
                continue
            _import_row(repo, project_id, source.id, row, result, row_number=row_number, mapping=mapping)
    return result


def import_markdown(
    repo: FoxBooRepository,
    project_id: str,
    path: str | Path,
    *,
    source_name: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> ImportResult:
    file_path = Path(path)
    source = repo.get_or_create_source(project_id, source_name or file_path.stem, source_type="manual_markdown")
    text = file_path.read_text(encoding="utf-8")
    result = ImportResult()
    with repo.transaction():
        _import_row(
            repo,
            project_id,
            source.id,
            {"title": file_path.stem, "text": text, "metadata": metadata or {}, "content_type": "markdown"},
            result,
            row_number=1,
        )
    return result


def import_url_list(
    repo: FoxBooRepository,
    project_id: str,
    urls: list[str],
    *,
    source_name: str | None = None,
) -> ImportResult:
    source = repo.get_or_create_source(project_id, source_name or "url_queue", source_type="url_queue")
    result = ImportResult()
    with repo.transaction():
        for index, url in enumerate(urls, start=1):
            canonical = canonicalize_url(url)
            if not canonical:
                result.errors.append(ImportErrorDetail(row_number=index, message="URL is empty"))
                continue
            if repo.raw_item_exists(project_id=project_id, source_id=source.id, url=canonical):
                result.skipped_existing += 1
                continue
            try:
                repo.insert_raw_item(
                    project_id=project_id,
                    source_id=source.id,
                    url=canonical,
                    raw_json={"url": url},
                    status="pending",
                    metadata={"import_mode": "url_queue"},
                )
                result.raw_items_created += 1
            except sqlite3.IntegrityError:
                result.skipped_existing += 1
    return result


def _import_row(
    repo: FoxBooRepository,
    project_id: str,
    source_id: str,
    row: dict[str, Any],
    result: ImportResult,
    *,
    row_number: int,
    mapping: dict[str, str] | None = None,
) -> None:
    mapped = _map_row(row, mapping or {})
    text = clean_text(mapped.get("text"))
    url = mapped.get("url")
    canonical_url = canonicalize_url(url)
    external_id = str(mapped.get("id")) if mapped.get("id") else _manual_row_external_id(
        mapped,
        text=text,
        canonical_url=canonical_url,
    )
    if not text and not url:
        result.errors.append(
            ImportErrorDetail(row_number=row_number, message="Row has neither text nor URL")
        )
        return
    if external_id and repo.raw_item_exists(project_id=project_id, source_id=source_id, external_id=external_id):
        result.skipped_existing += 1
        return
    if text and canonical_url and repo.content_item_exists(
        project_id=project_id,
        source_id=source_id,
        canonical_url=canonical_url,
    ):
        result.skipped_existing += 1
        return
    if not text and canonical_url and repo.raw_item_exists(project_id=project_id, source_id=source_id, url=canonical_url):
        result.skipped_existing += 1
        return

    try:
        raw = repo.insert_raw_item(
            project_id=project_id,
            source_id=source_id,
            external_id=external_id,
            url=canonical_url or url,
            raw_text=text or None,
            raw_json=row,
            metadata={"row_number": row_number, "source_metadata": mapped.get("metadata") or {}},
        )
        result.raw_items_created += 1
    except sqlite3.IntegrityError:
        result.skipped_existing += 1
        return

    if text:
        repo.insert_content_item(
            project_id=project_id,
            source_id=source_id,
            raw_item_id=raw.id,
            url=url,
            canonical_url=canonical_url,
            title=mapped.get("title"),
            body_text=text,
            platform=mapped.get("platform"),
            content_type=mapped.get("content_type") or "manual",
            published_at=mapped.get("published_at"),
            author_hash=hash_author(mapped.get("author"), salt=project_id),
            author_public_label=None,
            engagement=mapped.get("engagement") or {},
            metadata=mapped.get("metadata") or {},
        )
        result.content_items_created += 1


def _map_row(row: dict[str, Any], mapping: dict[str, str]) -> dict[str, Any]:
    def get(target: str, *aliases: str) -> Any:
        source_name = mapping.get(target)
        if source_name and source_name in row:
            return row.get(source_name)
        for alias in aliases:
            if alias in row:
                return row.get(alias)
        return None

    row_id = get("id", "id", "external_id")
    metadata = _parse_jsonish(get("metadata", "metadata") or {})
    if not isinstance(metadata, dict):
        metadata = {"metadata": metadata}
    metadata.update(_feature_metadata(row))
    if row_id and "external_id" not in metadata:
        metadata["external_id"] = str(row_id)
    engagement = _collect_engagement(row)
    return {
        "id": row_id,
        "title": get("title", "title", "name"),
        "text": get("text", *TEXT_ALIASES),
        "url": get("url", "url", "link"),
        "platform": get("platform", "platform", "source_platform"),
        "content_type": get("content_type", "content_type", "type"),
        "published_at": get("published_at", "published_at", "date", "created_at"),
        "author": get("author", "author", "user", "username"),
        "metadata": metadata,
        "engagement": engagement,
    }


def _manual_row_external_id(mapped: dict[str, Any], *, text: str, canonical_url: str | None) -> str:
    identity = {
        "url": canonical_url,
        "title": mapped.get("title"),
        "text": text,
        "platform": mapped.get("platform"),
        "content_type": mapped.get("content_type"),
        "published_at": mapped.get("published_at"),
        "author": mapped.get("author"),
        "metadata": mapped.get("metadata") or {},
        "engagement": mapped.get("engagement") or {},
    }
    payload = json.dumps(identity, sort_keys=True, ensure_ascii=True, default=str)
    return f"manual_{hashlib.sha256(payload.encode('utf-8')).hexdigest()[:24]}"


def _collect_engagement(row: dict[str, Any]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key in [
        "rating",
        "views",
        "view_count",
        "likes",
        "like_count",
        "comments",
        "comment_count",
        "shares",
        "share_count",
        "reposts",
        "saves",
        "favorites_count",
        "upvotes",
    ]:
        if key in row and row[key] not in {None, ""}:
            result[key] = row[key]
    raw = row.get("engagement")
    if raw:
        parsed = _parse_jsonish(raw)
        if isinstance(parsed, dict):
            result.update(parsed)
    return result


def _feature_metadata(row: dict[str, Any]) -> dict[str, Any]:
    metadata: dict[str, Any] = {}
    for key in FEATURE_METADATA_KEYS:
        if key in row and _has_value(row[key]):
            metadata[key] = row[key]
    return metadata


def _has_value(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    return True


def _parse_jsonish(value: Any) -> Any:
    if isinstance(value, (dict, list)):
        return value
    if not isinstance(value, str) or not value.strip():
        return {}
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return {"raw": value}
