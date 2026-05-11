"""Feature extraction for viral intelligence."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, Field

from foxboo_signal.normalize.text import hash_author
from foxboo_signal.normalize.url import canonicalize_url
from foxboo_signal.storage.models import ContentItem
from foxboo_signal.storage.repositories import FoxBooRepository

from .viral_utils import domain_for, engagement_score, isoformat, normalize_label, parse_timestamp, words

HASHTAG_RE = re.compile(r"(?<!\w)#([\w][\w.-]{1,80})", re.UNICODE)
MENTION_RE = re.compile(r"(?<!\w)@([\w][\w.-]{1,80})", re.UNICODE)
URL_RE = re.compile(r"https?://[^\s)>\"]+", re.IGNORECASE)
STOP_WORDS = {
    "about",
    "after",
    "again",
    "also",
    "because",
    "before",
    "from",
    "have",
    "into",
    "just",
    "like",
    "need",
    "only",
    "really",
    "that",
    "the",
    "this",
    "with",
    "would",
}


class ExtractedEntity(BaseModel):
    entity_type: str
    value: str
    normalized_value: str
    source: str = "deterministic"
    confidence: float = 1
    metadata: dict[str, Any] = Field(default_factory=dict)


@dataclass
class FeatureSet:
    item: ContentItem
    external_id: str | None = None
    creator_label: str | None = None
    creator_hash: str | None = None
    country: str | None = None
    location_name: str | None = None
    location_country: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    sound_id: str | None = None
    sound_name: str | None = None
    media_type: str | None = None
    format: str | None = None
    duration_seconds: float | None = None
    engagement_score: float = 0
    entities: list[ExtractedEntity] = field(default_factory=list)
    relations: list[dict[str, Any]] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


def extract_project_features(
    repo: FoxBooRepository,
    project_id: str,
    *,
    limit: int | None = None,
) -> dict[str, Any]:
    """Extract normalized features for all project content items."""
    items = repo.list_content_items(project_id)
    selected = items[:limit] if limit else items
    external_index = _external_index(items)
    total_entities = 0
    total_relations = 0
    for item in selected:
        feature_set = extract_item_features(item, external_index=external_index)
        repo.upsert_content_item_feature(
            project_id=item.project_id,
            content_item_id=item.id,
            platform=item.platform,
            external_id=feature_set.external_id,
            creator_hash=feature_set.creator_hash,
            creator_label=feature_set.creator_label,
            language=item.language,
            country=feature_set.country,
            location_name=feature_set.location_name,
            location_country=feature_set.location_country,
            latitude=feature_set.latitude,
            longitude=feature_set.longitude,
            sound_id=feature_set.sound_id,
            sound_name=feature_set.sound_name,
            media_type=feature_set.media_type,
            format=feature_set.format,
            duration_seconds=feature_set.duration_seconds,
            engagement_score=feature_set.engagement_score,
            published_at=item.published_at,
            collected_at=item.collected_at,
            metadata=feature_set.metadata,
        )
        stored_entities = repo.replace_content_item_entities(
            project_id=item.project_id,
            content_item_id=item.id,
            entities=[entity.model_dump() for entity in feature_set.entities],
        )
        repo.replace_item_relations(
            project_id=item.project_id,
            source_content_item_id=item.id,
            relations=feature_set.relations,
        )
        total_entities += len(stored_entities)
        total_relations += len(feature_set.relations)
    return {
        "items_processed": len(selected),
        "features_created": len(selected),
        "entities_created": total_entities,
        "relations_created": total_relations,
    }


def extract_item_features(
    item: ContentItem,
    *,
    external_index: dict[tuple[str | None, str], str] | None = None,
) -> FeatureSet:
    """Extract a deterministic feature set from one normalized content item."""
    metadata = item.metadata or {}
    external_id = _string(metadata.get("external_id") or metadata.get("id"))
    creator_label = item.author_public_label or _string(metadata.get("username") or metadata.get("author"))
    creator_hash = item.author_hash or hash_author(creator_label, salt=item.project_id)
    location = _location(metadata)
    sound_id = _string(
        metadata.get("sound_id")
        or metadata.get("music_id")
        or metadata.get("audio_id")
        or metadata.get("playlist_id")
    )
    sound_name = _string(metadata.get("sound_name") or metadata.get("music_name"))
    duration = _float(metadata.get("duration_seconds") or metadata.get("video_duration"))
    media_type = _string(metadata.get("media_type") or metadata.get("media_kind"))
    format_name = _string(metadata.get("format") or item.content_type)
    score = engagement_score(item.engagement or {})

    feature_set = FeatureSet(
        item=item,
        external_id=external_id,
        creator_label=creator_label,
        creator_hash=creator_hash,
        country=_string(item.country or metadata.get("country") or metadata.get("region_code")),
        location_name=location["name"],
        location_country=location["country"],
        latitude=location["latitude"],
        longitude=location["longitude"],
        sound_id=sound_id,
        sound_name=sound_name,
        media_type=media_type,
        format=format_name,
        duration_seconds=duration,
        engagement_score=score,
        metadata={
            "timestamp_quality": _timestamp_quality(item),
            "engagement_raw": item.engagement,
            "feature_sources": ["content_item", "metadata", "body_text"],
        },
    )
    seen: set[tuple[str, str]] = set()

    def add(entity_type: str, value: Any, *, source: str = "metadata", confidence: float = 1) -> None:
        if value is None or (isinstance(value, str) and not value.strip()):
            return
        if isinstance(value, list):
            for item_value in value:
                add(entity_type, item_value, source=source, confidence=confidence)
            return
        label = str(value).strip()
        if not label:
            return
        if entity_type in {"hashtag", "tag"} and not label.startswith("#"):
            label = f"#{label}"
        key = (entity_type, normalize_label(label))
        if key in seen:
            return
        seen.add(key)
        feature_set.entities.append(
            ExtractedEntity(
                entity_type=entity_type,
                value=label,
                normalized_value=key[1],
                source=source,
                confidence=confidence,
            )
        )

    add("creator", creator_label, source="content_item")
    add("platform", item.platform, source="content_item")
    add("content_type", item.content_type, source="content_item")
    add("country", feature_set.country, source="content_item")
    add("location", feature_set.location_name, source="metadata")
    add("sound", sound_id or sound_name, source="metadata")
    add("media_type", media_type, source="metadata")
    for key in ("hashtags", "hashtag_names", "tags"):
        add("hashtag" if "hash" in key else "tag", metadata.get(key), source="metadata")
    for mention in _metadata_mentions(metadata):
        add("mention", mention, source="metadata")
    for match in HASHTAG_RE.finditer(item.body_text):
        add("hashtag", match.group(1), source="body_text", confidence=0.95)
    for match in MENTION_RE.finditer(item.body_text):
        add("mention", f"@{match.group(1)}", source="body_text", confidence=0.9)
    for url in _urls(item):
        canonical = canonicalize_url(url)
        add("url", canonical or url, source="content_item")
        domain = domain_for(url)
        add("domain", domain, source="content_item", confidence=0.9)
    for phrase in _phrases(item.body_text):
        add("phrase", phrase, source="body_text", confidence=0.65)

    feature_set.relations = _relations(item, external_index or {})
    return feature_set


def _external_index(items: list[ContentItem]) -> dict[tuple[str | None, str], str]:
    index: dict[tuple[str | None, str], str] = {}
    for item in items:
        external_id = item.metadata.get("external_id")
        if external_id:
            index[(item.platform, str(external_id))] = item.id
    return index


def _urls(item: ContentItem) -> list[str]:
    values = [item.url, item.canonical_url]
    values.extend(URL_RE.findall(item.body_text))
    return [value for value in values if value]


def _metadata_mentions(metadata: dict[str, Any]) -> list[Any]:
    mentions = metadata.get("mentions") or metadata.get("video_mention_list") or []
    if isinstance(mentions, dict):
        mentions = mentions.values()
    return list(mentions) if isinstance(mentions, list) else [mentions]


def _phrases(text: str) -> list[str]:
    tokens = [token for token in words(text) if token not in STOP_WORDS]
    phrases: list[str] = []
    for size in (2, 3):
        for index in range(0, max(len(tokens) - size + 1, 0)):
            phrase = " ".join(tokens[index : index + size])
            if len(phrase) >= 8:
                phrases.append(phrase)
    return phrases[:8]


def _location(metadata: dict[str, Any]) -> dict[str, Any]:
    raw = metadata.get("location")
    location: dict[str, Any] = {}
    if isinstance(raw, dict):
        location.update(raw)
    elif raw:
        location["name"] = raw
    return {
        "name": _string(metadata.get("location_name") or location.get("name") or location.get("full_name")),
        "country": _string(metadata.get("location_country") or location.get("country")),
        "latitude": _float(metadata.get("latitude") or location.get("latitude")),
        "longitude": _float(metadata.get("longitude") or location.get("longitude")),
    }


def _relations(
    item: ContentItem,
    external_index: dict[tuple[str | None, str], str],
) -> list[dict[str, Any]]:
    metadata = item.metadata or {}
    relation_keys = {
        "reply_to": "reply",
        "parent_external_id": "parent",
        "repost_of": "repost",
        "quote_of": "quote",
        "duet_of": "duet",
        "stitch_of": "stitch",
    }
    source_external = _string(metadata.get("external_id"))
    relations: list[dict[str, Any]] = []
    for key, relation_type in relation_keys.items():
        target = _string(metadata.get(key))
        if not target:
            continue
        relations.append(
            {
                "relation_type": relation_type,
                "source_external_id": source_external,
                "target_external_id": target,
                "target_content_item_id": external_index.get((item.platform, target)),
                "platform": item.platform,
                "confidence": 0.85 if external_index.get((item.platform, target)) else 0.55,
                "observed_at": item.collected_at,
                "metadata": {"source_key": key},
            }
        )
    return relations


def _timestamp_quality(item: ContentItem) -> str:
    if parse_timestamp(item.published_at):
        return "published_at"
    if parse_timestamp(item.collected_at):
        return "collected_at"
    return "missing"


def _string(value: Any) -> str | None:
    if value in {None, ""}:
        return None
    return str(value).strip() or None


def _float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def feature_summary(row: ContentItem) -> dict[str, Any]:
    """Small inspection helper for dashboard and tests."""
    published = parse_timestamp(row.published_at)
    collected = parse_timestamp(row.collected_at)
    return {
        "content_item_id": row.id,
        "platform": row.platform,
        "published_at": isoformat(published),
        "collected_at": isoformat(collected),
        "url": row.canonical_url or row.url,
    }
