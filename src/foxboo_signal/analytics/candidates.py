"""Trend candidate generation from normalized viral features."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from foxboo_signal.storage.models import ContentItemEntity, TrendCandidate
from foxboo_signal.storage.repositories import FoxBooRepository

from .viral_utils import parse_timestamp

CANDIDATE_ENTITY_TYPES = {
    "hashtag": "hashtag",
    "tag": "tag",
    "sound": "sound",
    "url": "url",
    "domain": "domain",
    "location": "location",
    "country": "country",
    "phrase": "phrase",
    "creator": "creator",
}


def generate_trend_candidates(
    repo: FoxBooRepository,
    project_id: str,
    *,
    min_items: int = 1,
) -> dict[str, Any]:
    """Create or update trend candidates from content item entities."""
    watchlist_index = _watchlist_index(repo, project_id)
    entities = [
        entity
        for entity in repo.list_content_item_entities(project_id)
        if entity.entity_type in CANDIDATE_ENTITY_TYPES
    ]
    grouped: dict[tuple[str, str], list[ContentItemEntity]] = defaultdict(list)
    for entity in entities:
        grouped[(CANDIDATE_ENTITY_TYPES[entity.entity_type], entity.normalized_value)].append(entity)

    candidates: list[TrendCandidate] = []
    item_lookup = {item.id: item for item in repo.list_content_items(project_id)}
    for (candidate_type, normalized), rows in sorted(grouped.items()):
        item_ids = sorted({row.content_item_id for row in rows})
        if len(item_ids) < min_items:
            continue
        first_seen, last_seen = _time_bounds(item_ids, item_lookup)
        matches = watchlist_index.get((candidate_type, normalized), [])
        candidates.append(
            repo.upsert_trend_candidate(
                project_id=project_id,
                candidate_type=candidate_type,
                label=_best_label(rows),
                normalized_label=normalized,
                evidence_item_ids=item_ids,
                entity_ids=[row.id for row in rows],
                first_seen=first_seen,
                last_seen=last_seen,
                metadata={
                    "entity_type": rows[0].entity_type,
                    "watchlist_matches": matches,
                    "watchlist_boost": round(min(len(matches) * 0.05, 0.2), 4),
                    "source_count": len({item_lookup[item_id].source_id for item_id in item_ids if item_id in item_lookup}),
                    "platforms": sorted(
                        {
                            item_lookup[item_id].platform
                            for item_id in item_ids
                            if item_id in item_lookup and item_lookup[item_id].platform
                        }
                    ),
                },
            )
        )
    return {
        "candidates_created": len(candidates),
        "candidate_ids": [candidate.id for candidate in candidates],
    }


def _watchlist_index(repo: FoxBooRepository, project_id: str) -> dict[tuple[str, str], list[dict[str, Any]]]:
    index: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for watchlist in repo.list_watchlists(project_id, active=True):
        candidate_type = CANDIDATE_ENTITY_TYPES.get(watchlist.watchlist_type, watchlist.watchlist_type)
        for value in watchlist.values:
            normalized = value.strip().lower()
            if watchlist.watchlist_type in {"hashtag", "tag"} and not normalized.startswith("#"):
                normalized = f"#{normalized}"
            key = (candidate_type, normalized)
            index[key].append(
                {
                    "watchlist_id": watchlist.id,
                    "watchlist_name": watchlist.name,
                    "value": value,
                    "type": watchlist.watchlist_type,
                }
            )
    return index


def _best_label(rows: list[ContentItemEntity]) -> str:
    labels = sorted({row.value for row in rows}, key=lambda value: (len(value), value))
    return labels[0] if labels else rows[0].normalized_value


def _time_bounds(item_ids: list[str], item_lookup: dict[str, Any]) -> tuple[str | None, str | None]:
    values = []
    for item_id in item_ids:
        item = item_lookup.get(item_id)
        if not item:
            continue
        parsed = parse_timestamp(item.published_at) or parse_timestamp(item.collected_at)
        if parsed:
            values.append(parsed)
    if not values:
        return None, None
    return min(values).isoformat(), max(values).isoformat()
