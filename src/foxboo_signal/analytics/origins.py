"""Origin tracing for viral trend candidates."""

from __future__ import annotations

from typing import Any

from foxboo_signal.storage.models import ContentItem, OriginCandidate
from foxboo_signal.storage.repositories import FoxBooRepository

from .viral_utils import isoformat, parse_timestamp


def trace_trend_origins(repo: FoxBooRepository, project_id: str) -> dict[str, Any]:
    """Trace earliest known and relation-backed origin candidates."""
    repo.clear_origin_candidates(project_id)
    items = {item.id: item for item in repo.list_content_items(project_id)}
    relations = repo.list_item_relations(project_id)
    origins: list[OriginCandidate] = []
    for candidate in repo.list_trend_candidates(project_id):
        evidence = [items[item_id] for item_id in candidate.evidence_item_ids if item_id in items]
        ranked = sorted(evidence, key=_origin_sort_key)
        for rank, item in enumerate(ranked[:5], start=1):
            origin_type, relation_bonus, relation_reason = _origin_type(item, relations, candidate.evidence_item_ids)
            confidence = _confidence(item, evidence_count=len(evidence), rank=rank, relation_bonus=relation_bonus)
            reason = relation_reason or _reason(origin_type, rank)
            origins.append(
                repo.upsert_origin_candidate(
                    project_id=project_id,
                    candidate_id=candidate.id,
                    content_item_id=item.id,
                    origin_type=origin_type,
                    origin_rank=rank,
                    confidence=confidence,
                    reason=reason,
                    first_seen_at=item.collected_at,
                    published_at=item.published_at,
                    evidence={
                        "label": candidate.label,
                        "candidate_type": candidate.candidate_type,
                        "url": item.canonical_url or item.url,
                        "platform": item.platform,
                        "timestamp_quality": "published_at" if parse_timestamp(item.published_at) else "collected_at",
                    },
                )
            )
    return {"origins_created": len(origins)}


def _origin_sort_key(item: ContentItem) -> tuple[str, str]:
    timestamp = parse_timestamp(item.published_at) or parse_timestamp(item.collected_at)
    return (isoformat(timestamp) or "9999-12-31T00:00:00+00:00", item.id)


def _origin_type(
    item: ContentItem,
    relations: list[dict[str, Any]],
    candidate_item_ids: list[str],
) -> tuple[str, float, str | None]:
    for relation in relations:
        if (
            relation.get("target_content_item_id") == item.id
            and relation.get("source_content_item_id") in candidate_item_ids
        ):
            return (
                "proven_relation_origin",
                0.2,
                f"Another candidate item points to this item through a native {relation['relation_type']} relation.",
            )
        if relation.get("source_content_item_id") != item.id:
            continue
        if relation.get("target_external_id"):
            return (
                "probable_origin",
                0.08,
                f"Native {relation['relation_type']} relation points to external id {relation['target_external_id']}.",
            )
    return "earliest_observed", 0, None


def _confidence(item: ContentItem, *, evidence_count: int, rank: int, relation_bonus: float) -> float:
    score = 0.45
    if parse_timestamp(item.published_at):
        score += 0.2
    elif parse_timestamp(item.collected_at):
        score += 0.1
    score += max(0, 0.15 - ((rank - 1) * 0.03))
    score += min(evidence_count / 20, 0.1)
    score += relation_bonus
    return round(min(score, 0.95), 4)


def _reason(origin_type: str, rank: int) -> str:
    if origin_type == "earliest_observed" and rank == 1:
        return "Earliest known evidence in the local collected dataset."
    if origin_type == "earliest_observed":
        return "Earlier evidence exists, but this item remains a nearby origin candidate."
    return "Origin candidate inferred from available evidence."
