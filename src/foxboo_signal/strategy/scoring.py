"""Opportunity scoring with visible components."""

from __future__ import annotations

from collections import Counter
from typing import Any

from foxboo_signal.storage.models import Score
from foxboo_signal.storage.repositories import FoxBooRepository

RISK_SCORE = {"low": 0.05, "medium": 0.35, "high": 0.75, "unknown": 0.45}
DEFAULT_WEIGHTS = {
    "trend_growth": 0.25,
    "engagement_velocity": 0.20,
    "pain_intensity": 0.20,
    "competitor_gap": 0.15,
    "audience_fit": 0.10,
    "creative_feasibility": 0.10,
    "risk_score": 0.20,
}


def score_opportunities(repo: FoxBooRepository, project_id: str) -> list[Score]:
    """Score stored insights and topics with the documented opportunity formula."""
    project = repo.get_project(project_id)
    weights = _weights(project.scoring_weights if project else {})
    scores: list[Score] = []
    content_items = {item.id: item for item in repo.list_content_items(project_id)}
    source_by_item = {item.id: item.source_id or "unknown" for item in content_items.values()}
    trend_growth = _project_trend_growth(repo, project_id)

    for insight in repo.list_insights(project_id):
        evidence_count = len(insight.evidence_item_ids)
        source_spread = len({source_by_item.get(item_id, "unknown") for item_id in insight.evidence_item_ids})
        evidence_items = [content_items[item_id] for item_id in insight.evidence_item_ids if item_id in content_items]
        components = {
            "trend_growth": trend_growth,
            "engagement_velocity": _engagement_velocity(evidence_items),
            "pain_intensity": _pain_intensity(insight, evidence_count),
            "competitor_gap": _competitor_gap(insight),
            "audience_fit": _audience_fit(project.target_audience if project else None, insight.text),
            "creative_feasibility": _creative_feasibility(insight.insight_type, evidence_count, source_spread),
            "risk_score": RISK_SCORE.get(insight.claim_risk, RISK_SCORE["unknown"]),
        }
        value = _clamp(
            (weights["trend_growth"] * components["trend_growth"])
            + (weights["engagement_velocity"] * components["engagement_velocity"])
            + (weights["pain_intensity"] * components["pain_intensity"])
            + (weights["competitor_gap"] * components["competitor_gap"])
            + (weights["audience_fit"] * components["audience_fit"])
            + (weights["creative_feasibility"] * components["creative_feasibility"])
            - (weights["risk_score"] * components["risk_score"])
        )
        scores.append(
            repo.insert_score(
                project_id=project_id,
                target_type="insight",
                target_id=insight.id,
                score_name="opportunity",
                score_value=round(value, 4),
                components=components | {"weights": weights},
                explanation=(
                    "Opportunity score uses trend growth, engagement velocity, pain intensity, "
                    "competitor gap, audience fit, creative feasibility, and risk."
                ),
            )
        )

    for topic in repo.list_topics(project_id):
        item_count = len(topic.item_ids)
        source_count = len(topic.source_distribution)
        sentiment = Counter(topic.sentiment)
        demand_signal = min(item_count / 8, 1)
        spread = min(source_count / 3, 1)
        positive = float(sentiment.get("positive", 0))
        negative = float(sentiment.get("negative", 0))
        tension = min((positive + negative) / max(item_count, 1), 1)
        components = {
            "trend_growth": trend_growth,
            "engagement_velocity": _engagement_velocity(
                [content_items[item_id] for item_id in topic.item_ids if item_id in content_items]
            ),
            "pain_intensity": tension,
            "competitor_gap": min(topic.label.casefold().count("competitor") + demand_signal, 1),
            "audience_fit": _audience_fit(project.target_audience if project else None, " ".join(topic.keywords)),
            "creative_feasibility": _clamp((demand_signal * 0.6) + (spread * 0.4)),
            "risk_score": RISK_SCORE["low"],
        }
        value = _clamp(
            (weights["trend_growth"] * components["trend_growth"])
            + (weights["engagement_velocity"] * components["engagement_velocity"])
            + (weights["pain_intensity"] * components["pain_intensity"])
            + (weights["competitor_gap"] * components["competitor_gap"])
            + (weights["audience_fit"] * components["audience_fit"])
            + (weights["creative_feasibility"] * components["creative_feasibility"])
            - (weights["risk_score"] * components["risk_score"])
        )
        scores.append(
            repo.insert_score(
                project_id=project_id,
                target_type="topic",
                target_id=topic.id,
                score_name="opportunity",
                score_value=round(value, 4),
                components=components | {
                    "item_count": item_count,
                    "source_count": source_count,
                    "demand_signal": demand_signal,
                    "source_spread": spread,
                    "sentiment_tension": tension,
                    "weights": weights,
                },
                explanation="Topic opportunity score uses configured opportunity weights and source evidence.",
            )
        )

    return scores


def rank_scores(scores: list[Score], *, limit: int = 10) -> list[dict[str, Any]]:
    return [
        {
            "target_type": score.target_type,
            "target_id": score.target_id,
            "score": score.score_value,
            "components": score.components,
            "explanation": score.explanation,
        }
        for score in sorted(scores, key=lambda item: item.score_value, reverse=True)[:limit]
    ]


def _weights(configured: dict[str, Any]) -> dict[str, float]:
    weights = dict(DEFAULT_WEIGHTS)
    for key, value in configured.items():
        if key in weights:
            weights[key] = max(0, float(value))
    return weights


def _project_trend_growth(repo: FoxBooRepository, project_id: str) -> float:
    values = [observation.growth_score for observation in repo.list_trend_observations(project_id)]
    return _clamp(sum(values) / len(values)) if values else 0


def _engagement_velocity(items: list[Any]) -> float:
    if not items:
        return 0
    total = 0.0
    for item in items:
        engagement = item.engagement or {}
        total += (
            float(engagement.get("views") or 0) * 0.001
            + float(engagement.get("likes") or 0) * 0.01
            + float(engagement.get("comments") or 0) * 0.04
            + float(engagement.get("shares") or 0) * 0.06
            + float(engagement.get("upvotes") or 0) * 0.01
        )
    return _clamp(total / max(len(items), 1))


def _pain_intensity(insight: Any, evidence_count: int) -> float:
    type_bonus = _type_bonus(insight.insight_type)
    confidence = max(0, min(insight.confidence, 1))
    evidence = min(evidence_count / 5, 1)
    return _clamp((type_bonus * 0.45) + (confidence * 0.35) + (evidence * 0.20))


def _competitor_gap(insight: Any) -> float:
    text = f"{insight.insight_type} {insight.text} {insight.summary or ''}".casefold()
    if any(marker in text for marker in ["competitor", "alternative", "instead", "current solution"]):
        return 0.85
    if insight.insight_type in {"objection", "missing_feature", "pain_point"}:
        return 0.55
    return 0.25


def _audience_fit(target_audience: str | None, text: str | None) -> float:
    if not target_audience:
        return 0.5
    audience_terms = {term for term in target_audience.casefold().replace(",", " ").split() if len(term) > 2}
    if not audience_terms:
        return 0.5
    text_terms = set((text or "").casefold().replace(",", " ").split())
    return _clamp(len(audience_terms & text_terms) / len(audience_terms))


def _creative_feasibility(insight_type: str, evidence_count: int, source_spread: int) -> float:
    type_component = {
        "pain_point": 0.85,
        "desire": 0.8,
        "hook_pattern": 0.9,
        "missing_feature": 0.7,
        "objection": 0.6,
        "risk": 0.25,
    }.get(insight_type, 0.5)
    return _clamp((type_component * 0.6) + (min(evidence_count / 5, 1) * 0.25) + (min(source_spread / 3, 1) * 0.15))


def _type_bonus(insight_type: str) -> float:
    return {
        "pain_point": 0.9,
        "desire": 0.8,
        "objection": 0.75,
        "hook_pattern": 0.7,
        "praise": 0.45,
        "risk": 0.2,
    }.get(insight_type, 0.5)


def _clamp(value: float) -> float:
    return max(0, min(value, 1))
