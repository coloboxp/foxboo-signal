"""Time-series trend metrics for viral intelligence."""

from __future__ import annotations

import statistics
from collections import defaultdict
from dataclasses import dataclass
from typing import Any

from foxboo_signal.storage.models import ContentItem, ContentItemFeature, TrendObservation
from foxboo_signal.storage.repositories import FoxBooRepository

from .viral_utils import (
    bucket_end,
    bucket_hours,
    bucket_start,
    clamp,
    isoformat,
    normalized_entropy,
    parse_timestamp,
    sigmoid,
)


@dataclass
class BucketStats:
    item_ids: list[str]
    creators: list[str]
    platforms: list[str]
    countries: list[str]
    engagement: float


def compute_trend_observations(
    repo: FoxBooRepository,
    project_id: str,
    *,
    bucket: str = "day",
) -> dict[str, Any]:
    """Compute window metrics for all trend candidates."""
    candidates = repo.list_trend_candidates(project_id)
    items = {item.id: item for item in repo.list_content_items(project_id)}
    features = {feature.content_item_id: feature for feature in repo.list_content_item_features(project_id)}
    observations: list[TrendObservation] = []
    for candidate in candidates:
        observations.extend(
            _candidate_observations(
                repo,
                project_id,
                candidate.id,
                candidate.evidence_item_ids,
                items=items,
                features=features,
                bucket=bucket,
            )
        )
    return {
        "candidates_observed": len(candidates),
        "observations_created": len(observations),
    }


def latest_observations(repo: FoxBooRepository, project_id: str) -> dict[str, TrendObservation]:
    latest: dict[str, TrendObservation] = {}
    for observation in repo.list_trend_observations(project_id):
        previous = latest.get(observation.candidate_id)
        if previous is None or observation.window_start > previous.window_start:
            latest[observation.candidate_id] = observation
    return latest


def _candidate_observations(
    repo: FoxBooRepository,
    project_id: str,
    candidate_id: str,
    item_ids: list[str],
    *,
    items: dict[str, ContentItem],
    features: dict[str, ContentItemFeature],
    bucket: str,
) -> list[TrendObservation]:
    grouped: dict[str, BucketStats] = defaultdict(
        lambda: BucketStats(item_ids=[], creators=[], platforms=[], countries=[], engagement=0)
    )
    for item_id in item_ids:
        item = items.get(item_id)
        if not item:
            continue
        feature = features.get(item_id)
        timestamp = parse_timestamp(item.published_at) or parse_timestamp(item.collected_at)
        if not timestamp:
            continue
        start = bucket_start(timestamp, bucket)
        key = isoformat(start)
        if key is None:
            continue
        stats = grouped[key]
        stats.item_ids.append(item_id)
        creator = (feature.creator_hash if feature else item.author_hash) or "unknown"
        stats.creators.append(creator)
        stats.platforms.append(item.platform or "unknown")
        stats.countries.append((feature.country if feature else item.country) or "unknown")
        stats.engagement += float(feature.engagement_score if feature else 0)

    created: list[TrendObservation] = []
    previous_velocity = 0.0
    previous_counts: list[int] = []
    sorted_keys = sorted(grouped)
    total_seen_before = 0
    for key in sorted_keys:
        start = parse_timestamp(key)
        if not start:
            continue
        stats = grouped[key]
        mention_count = len(stats.item_ids)
        hours = bucket_hours(bucket)
        mention_velocity = mention_count / hours
        engagement_velocity = stats.engagement / hours
        acceleration = mention_velocity - previous_velocity
        baseline_mean = statistics.mean(previous_counts) if previous_counts else 0
        baseline_std = statistics.pstdev(previous_counts) if len(previous_counts) > 1 else 0
        growth_z = (mention_count - baseline_mean) / max(baseline_std, 1)
        growth_score = sigmoid(growth_z)
        novelty_score = clamp(1 / (1 + total_seen_before))
        source_spread = normalized_entropy(stats.platforms)
        creator_spread = normalized_entropy(stats.creators)
        geo_spread = normalized_entropy(stats.countries)
        confidence = clamp(
            0.35
            + min(mention_count / 10, 0.25)
            + (source_spread * 0.15)
            + (creator_spread * 0.15)
            + (0.1 if stats.engagement > 0 else 0)
        )
        components = {
            "item_ids": sorted(stats.item_ids),
            "baseline_mean": round(float(baseline_mean), 4),
            "baseline_std": round(float(baseline_std), 4),
            "growth_z": round(float(growth_z), 4),
            "hours": hours,
        }
        created.append(
            repo.upsert_trend_observation(
                project_id=project_id,
                candidate_id=candidate_id,
                window_start=isoformat(start) or key,
                window_end=isoformat(bucket_end(start, bucket)) or key,
                bucket=bucket,
                mention_count=mention_count,
                unique_creators=len(set(stats.creators)),
                total_engagement=round(stats.engagement, 4),
                mention_velocity=round(mention_velocity, 4),
                engagement_velocity=round(engagement_velocity, 4),
                acceleration=round(acceleration, 4),
                growth_score=round(growth_score, 4),
                source_spread=round(source_spread, 4),
                creator_spread=round(creator_spread, 4),
                geo_spread=round(geo_spread, 4),
                novelty_score=round(novelty_score, 4),
                confidence=round(confidence, 4),
                components=components,
            )
        )
        previous_velocity = mention_velocity
        previous_counts.append(mention_count)
        total_seen_before += mention_count
    return created
