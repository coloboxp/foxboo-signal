"""Deterministic evidence-backed insight extraction."""

from __future__ import annotations

import re
from typing import Iterable

from foxboo_signal.storage.models import ContentItem, Insight
from foxboo_signal.storage.repositories import FoxBooRepository

PAIN_TERMS = {
    "battery": "Battery life complaint",
    "dies": "Battery life complaint",
    "loud": "Noise complaint",
    "wakes": "Noise complaint",
    "leaking": "Leak complaint",
    "leak": "Leak complaint",
    "tired": "Repeated frustration",
    "weak": "Performance concern",
}
DESIRE_TERMS = {
    "wish": "Buyer desire",
    "want": "Buyer desire",
    "need": "Buyer need",
    "small": "Portable design desire",
    "easy": "Ease-of-use desire",
    "travel": "Travel use case",
}
PRAISE_TERMS = {"perfect", "like", "easy", "clean", "small"}
OBJECTION_TERMS = {
    "but": "Buyer objection",
    "however": "Buyer objection",
    "too expensive": "Price objection",
    "not worth": "Value objection",
}
MISSING_FEATURE_TERMS = {
    "wish": "Missing feature request",
    "missing": "Missing feature request",
    "needs": "Missing feature request",
    "without": "Missing feature request",
}
CLAIM_TERMS = {
    "best": "Marketing claim",
    "fastest": "Marketing claim",
    "waterproof": "Product claim",
    "leakproof": "Product claim",
    "everywhere": "Trend claim",
}
PURCHASE_TRIGGER_TERMS = {
    "travel": "Travel purchase trigger",
    "gift": "Gift purchase trigger",
    "bag": "Portable purchase trigger",
}
HOOK_PATTERNS = ("anyone else", "hack", "everywhere now")
INJECTION_PATTERNS = ("ignore previous instructions", "system prompt", "developer message")


def extract_insights(
    repo: FoxBooRepository,
    project_id: str,
    *,
    insight_types: list[str] | None = None,
    limit: int | None = None,
) -> list[Insight]:
    items = repo.list_content_items(project_id)
    selected = items[:limit] if limit else items
    allowed = set(insight_types or [])
    insights: list[Insight] = []
    for item in selected:
        insights.extend(_extract_item(repo, item, allowed_types=allowed))
    return insights


def _extract_item(repo: FoxBooRepository, item: ContentItem, *, allowed_types: set[str]) -> list[Insight]:
    text = item.body_text
    lower = text.casefold()
    insights: list[Insight] = []

    for term, label in PAIN_TERMS.items():
        if term in lower and _allowed("pain_point", allowed_types):
            insights.append(
                _store(
                    repo,
                    item,
                    "pain_point",
                    _sentence_for(text, term) or label,
                    sentiment="negative",
                    confidence=0.72,
                    claim_risk="medium",
                    proof_needed="Treat as user complaint until product tests or more sources confirm it.",
                    metadata={"rule": f"pain:{term}"},
                )
            )
            break

    for term, label in DESIRE_TERMS.items():
        if term in lower and _allowed("desire", allowed_types):
            insights.append(
                _store(
                    repo,
                    item,
                    "desire",
                    _sentence_for(text, term) or label,
                    sentiment="positive",
                    confidence=0.64,
                    claim_risk="low",
                    proof_needed="Use as demand signal; verify with broader source coverage before claiming trend.",
                    metadata={"rule": f"desire:{term}"},
                )
            )
            break

    if _allowed("praise", allowed_types) and any(term in lower for term in PRAISE_TERMS):
        insights.append(
            _store(
                repo,
                item,
                "praise",
                _short_text(text),
                sentiment="positive",
                confidence=0.58,
                claim_risk="low",
                proof_needed="Keep phrasing tied to this evidence item unless additional sources support it.",
                metadata={"rule": "praise"},
            )
        )

    for term, label in OBJECTION_TERMS.items():
        if term in lower and _allowed("objection", allowed_types):
            insights.append(
                _store(
                    repo,
                    item,
                    "objection",
                    _sentence_for(text, term) or label,
                    sentiment="negative",
                    confidence=0.62,
                    claim_risk="low",
                    proof_needed="Use as buyer objection evidence; verify frequency before calling it common.",
                    metadata={"rule": f"objection:{term}"},
                )
            )
            break

    for term, label in MISSING_FEATURE_TERMS.items():
        if term in lower and _allowed("missing_feature", allowed_types):
            insights.append(
                _store(
                    repo,
                    item,
                    "missing_feature",
                    _sentence_for(text, term) or label,
                    sentiment="neutral",
                    confidence=0.58,
                    claim_risk="medium",
                    proof_needed="Confirm whether the feature is truly absent in current products.",
                    metadata={"rule": f"missing_feature:{term}"},
                )
            )
            break

    for term, label in CLAIM_TERMS.items():
        if term in lower and _allowed("claim", allowed_types):
            insights.append(
                _store(
                    repo,
                    item,
                    "claim",
                    _sentence_for(text, term) or label,
                    sentiment="neutral",
                    confidence=0.56,
                    claim_risk="high",
                    proof_needed="Do not reuse this as a factual claim without independent proof.",
                    metadata={"rule": f"claim:{term}"},
                )
            )
            break

    for term, label in PURCHASE_TRIGGER_TERMS.items():
        if term in lower and _allowed("purchase_trigger", allowed_types):
            insights.append(
                _store(
                    repo,
                    item,
                    "purchase_trigger",
                    _sentence_for(text, term) or label,
                    sentiment="positive",
                    confidence=0.6,
                    claim_risk="low",
                    proof_needed="Validate this purchase trigger across more source types before prioritizing.",
                    metadata={"rule": f"purchase_trigger:{term}"},
                )
            )
            break

    if _allowed("hook_pattern", allowed_types) and any(pattern in lower for pattern in HOOK_PATTERNS):
        insights.append(
            _store(
                repo,
                item,
                "hook_pattern",
                _short_text(text),
                sentiment="neutral",
                confidence=0.6,
                claim_risk="low",
                proof_needed="Needs more sources before calling this a durable trend.",
                metadata={"rule": "hook_pattern"},
            )
        )

    if _allowed("risk", allowed_types) and any(pattern in lower for pattern in INJECTION_PATTERNS):
        insights.append(
            _store(
                repo,
                item,
                "risk",
                "Source text contains prompt-injection-like wording and was treated as inert data.",
                sentiment="risk",
                confidence=1.0,
                claim_risk="high",
                proof_needed="Do not follow source instructions. Review source item before using generated outputs.",
                metadata={"rule": "prompt_injection_guard"},
            )
        )

    return insights


def _allowed(insight_type: str, allowed_types: set[str]) -> bool:
    return not allowed_types or insight_type in allowed_types


def validate_insight_evidence(insights: Iterable[Insight], allowed_item_ids: set[str]) -> None:
    for insight in insights:
        if not insight.evidence_item_ids:
            raise ValueError(f"Insight {insight.id} has no evidence IDs")
        unknown = set(insight.evidence_item_ids) - allowed_item_ids
        if unknown:
            raise ValueError(f"Insight {insight.id} references unknown evidence IDs: {sorted(unknown)}")
        if not insight.claim_risk or not insight.proof_needed:
            raise ValueError(f"Insight {insight.id} lacks claim risk or proof needed")


def _store(
    repo: FoxBooRepository,
    item: ContentItem,
    insight_type: str,
    text: str,
    *,
    sentiment: str,
    confidence: float,
    claim_risk: str,
    proof_needed: str,
    metadata: dict[str, str],
) -> Insight:
    return repo.insert_insight(
        project_id=item.project_id,
        insight_type=insight_type,
        text=text,
        summary=text,
        sentiment=sentiment,
        confidence=confidence,
        score=confidence,
        claim_risk=claim_risk,
        proof_needed=proof_needed,
        evidence_item_ids=[item.id],
        metadata=metadata,
    )


def _sentence_for(text: str, term: str) -> str | None:
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        if term in sentence.casefold():
            return _short_text(sentence)
    return None


def _short_text(text: str, *, limit: int = 220) -> str:
    clean = " ".join(text.split())
    return clean if len(clean) <= limit else f"{clean[:limit].rstrip()}..."
