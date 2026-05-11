"""Deterministic topic clustering for offline MVP runs."""

from __future__ import annotations

import re
from collections import Counter, defaultdict

from foxboo_signal.storage.models import ContentItem, Topic
from foxboo_signal.storage.repositories import FoxBooRepository

TOPIC_KEYWORDS: dict[str, tuple[str, ...]] = {
    "Battery and power": ("battery", "charge", "charged", "dies", "power"),
    "Noise and comfort": ("noise", "loud", "quiet", "wakes", "sleep"),
    "Leaks and mess": ("leak", "leaking", "mess", "spill", "sticky"),
    "Portability": ("small", "portable", "travel", "pocket", "bag"),
    "Ease of use": ("easy", "simple", "clean", "setup", "install"),
    "Price and value": ("cheap", "expensive", "price", "worth", "value"),
    "Performance": ("fast", "slow", "weak", "strong", "works", "broken"),
}
STOP_WORDS = {
    "about",
    "after",
    "again",
    "also",
    "because",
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


def cluster_topics(repo: FoxBooRepository, project_id: str, *, num_topics: int | None = None) -> list[Topic]:
    """Cluster content items with deterministic keyword rules.

    This is intentionally offline. Optional embedding and BERTopic paths can be
    added later without changing the stored topic contract.
    """
    groups: dict[str, list[ContentItem]] = defaultdict(list)
    for item in repo.list_content_items(project_id):
        groups[_label_for(item.body_text)].append(item)

    topics: list[Topic] = []
    sorted_groups = sorted(groups.items(), key=lambda entry: (-len(entry[1]), entry[0]))
    if num_topics is not None:
        sorted_groups = sorted_groups[:num_topics]
    for label, items in sorted_groups:
        keywords = _keywords_for([item.body_text for item in items])
        topics.append(
            repo.insert_topic(
                project_id=project_id,
                label=label,
                summary=f"{len(items)} source items discuss {label.casefold()}.",
                keywords=keywords,
                item_ids=[item.id for item in items],
                sentiment=_sentiment_counts(items),
                source_distribution=_source_counts(items),
            )
        )
    return topics


def _label_for(text: str) -> str:
    lower = text.casefold()
    for label, keywords in TOPIC_KEYWORDS.items():
        if any(keyword in lower for keyword in keywords):
            return label
    keywords = _keywords_for([text], limit=1)
    return keywords[0].title() if keywords else "General discussion"


def _keywords_for(texts: list[str], *, limit: int = 5) -> list[str]:
    counter: Counter[str] = Counter()
    for text in texts:
        for word in re.findall(r"[a-zA-Z][a-zA-Z0-9_-]{2,}", text.casefold()):
            if word not in STOP_WORDS:
                counter[word] += 1
    return [word for word, _ in counter.most_common(limit)]


def _sentiment_counts(items: list[ContentItem]) -> dict[str, int]:
    counts = {"positive": 0, "negative": 0, "neutral": 0}
    for item in items:
        lower = item.body_text.casefold()
        if any(term in lower for term in ("love", "perfect", "easy", "clean", "great")):
            counts["positive"] += 1
        elif any(term in lower for term in ("hate", "bad", "dies", "leak", "weak", "loud")):
            counts["negative"] += 1
        else:
            counts["neutral"] += 1
    return counts


def _source_counts(items: list[ContentItem]) -> dict[str, int]:
    counts: Counter[str] = Counter()
    for item in items:
        counts[item.source_id or "unknown"] += 1
    return dict(counts)
