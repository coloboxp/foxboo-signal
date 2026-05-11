"""Explainable viral and pre-viral trend scoring."""

from __future__ import annotations

from typing import Any

from foxboo_signal.storage.models import Score
from foxboo_signal.storage.repositories import FoxBooRepository

from foxboo_signal.analytics.trends import latest_observations
from foxboo_signal.analytics.viral_utils import clamp


def score_viral_trends(repo: FoxBooRepository, project_id: str) -> dict[str, Any]:
    """Score trend candidates with separate viral and pre-viral formulas."""
    repo.clear_scores(project_id, target_type="trend_candidate", score_names={"viral", "pre_viral"})
    candidates = repo.list_trend_candidates(project_id)
    observations = latest_observations(repo, project_id)
    origins = _origin_confidence(repo, project_id)
    created: list[Score] = []
    for candidate in candidates:
        observation = observations.get(candidate.id)
        if observation is None:
            continue
        origin_confidence = origins.get(candidate.id, 0)
        risk_penalty = _risk_penalty(candidate.metadata)
        watchlist_boost = float(candidate.metadata.get("watchlist_boost") or 0)
        viral_components = {
            "engagement_velocity": _velocity_component(observation.engagement_velocity),
            "mention_velocity": _velocity_component(observation.mention_velocity),
            "acceleration": _acceleration_component(observation.acceleration),
            "spread": _spread(observation),
            "graph_centrality": _graph_proxy(observation),
            "sustainedness": _sustainedness(observation),
            "confidence": observation.confidence,
            "origin_confidence": origin_confidence,
            "watchlist_boost": watchlist_boost,
            "risk_penalty": risk_penalty,
        }
        viral_value = clamp(
            0.25 * viral_components["engagement_velocity"]
            + 0.20 * viral_components["mention_velocity"]
            + 0.15 * viral_components["acceleration"]
            + 0.15 * viral_components["spread"]
            + 0.10 * viral_components["graph_centrality"]
            + 0.10 * viral_components["sustainedness"]
            + 0.05 * viral_components["confidence"]
            + watchlist_boost
            - risk_penalty
        )
        pre_viral_components = {
            "growth": observation.growth_score,
            "acceleration": _acceleration_component(observation.acceleration),
            "novelty": observation.novelty_score,
            "source_spread": observation.source_spread,
            "creator_spread": observation.creator_spread,
            "bridge_amplification": _graph_proxy(observation),
            "geo_spread": observation.geo_spread,
            "watchlist_boost": watchlist_boost,
            "risk_penalty": risk_penalty,
        }
        pre_viral_value = clamp(
            0.25 * pre_viral_components["growth"]
            + 0.20 * pre_viral_components["acceleration"]
            + 0.15 * pre_viral_components["novelty"]
            + 0.15 * pre_viral_components["source_spread"]
            + 0.10 * pre_viral_components["creator_spread"]
            + 0.10 * pre_viral_components["bridge_amplification"]
            + 0.05 * pre_viral_components["geo_spread"]
            + watchlist_boost
            - risk_penalty
        )
        created.append(
            repo.insert_score(
                project_id=project_id,
                target_type="trend_candidate",
                target_id=candidate.id,
                score_name="viral",
                score_value=round(viral_value, 4),
                components=viral_components,
                explanation="Viral score balances velocity, acceleration, spread, centrality, confidence, and risk.",
            )
        )
        created.append(
            repo.insert_score(
                project_id=project_id,
                target_type="trend_candidate",
                target_id=candidate.id,
                score_name="pre_viral",
                score_value=round(pre_viral_value, 4),
                components=pre_viral_components,
                explanation="Pre-viral score favors early growth, acceleration, novelty, spread, and low risk.",
            )
        )
    return {
        "scores_created": len(created),
        "top_scores": [score.model_dump() for score in sorted(created, key=lambda row: row.score_value, reverse=True)[:10]],
    }


def _origin_confidence(repo: FoxBooRepository, project_id: str) -> dict[str, float]:
    values: dict[str, float] = {}
    for origin in repo.list_origin_candidates(project_id):
        values[origin.candidate_id] = max(values.get(origin.candidate_id, 0), origin.confidence)
    return values


def _velocity_component(value: float) -> float:
    return clamp(value / 25)


def _acceleration_component(value: float) -> float:
    return clamp((value + 5) / 10)


def _spread(observation: Any) -> float:
    return clamp((observation.source_spread + observation.creator_spread + observation.geo_spread) / 3)


def _graph_proxy(observation: Any) -> float:
    return clamp((observation.source_spread * 0.4) + (observation.creator_spread * 0.6))


def _sustainedness(observation: Any) -> float:
    return clamp(min(observation.mention_count, 10) / 10)


def _risk_penalty(metadata: dict[str, Any]) -> float:
    risk = str(metadata.get("risk") or metadata.get("claim_risk") or "low").casefold()
    return {"low": 0.02, "medium": 0.12, "high": 0.25, "unknown": 0.08}.get(risk, 0.08)
