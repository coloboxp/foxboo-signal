"""Shared helpers for viral intelligence analytics."""

from __future__ import annotations

import math
import re
from collections import Counter
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import urlparse

from foxboo_signal.normalize.url import canonicalize_url


WORD_RE = re.compile(r"[a-zA-Z][a-zA-Z0-9_'-]{2,}")


def normalize_label(value: str) -> str:
    """Normalize a trend/entity label into a stable grouping key."""
    return re.sub(r"\s+", " ", value.strip().casefold()).strip()


def parse_timestamp(value: Any) -> datetime | None:
    """Parse common API timestamp shapes into UTC datetimes."""
    if value in {None, ""}:
        return None
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(float(value), tz=UTC)
    text = str(value).strip()
    if not text:
        return None
    if text.isdigit():
        number = int(text)
        if number > 10_000_000_000:
            number = number // 1000
        return datetime.fromtimestamp(number, tz=UTC)
    if text.endswith("Z"):
        text = f"{text[:-1]}+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def isoformat(value: datetime | None) -> str | None:
    if value is None:
        return None
    return value.astimezone(UTC).isoformat()


def bucket_start(value: datetime, bucket: str) -> datetime:
    if bucket == "hour":
        return value.replace(minute=0, second=0, microsecond=0)
    if bucket == "15m":
        minute = (value.minute // 15) * 15
        return value.replace(minute=minute, second=0, microsecond=0)
    return value.replace(hour=0, minute=0, second=0, microsecond=0)


def bucket_end(value: datetime, bucket: str) -> datetime:
    if bucket == "hour":
        return value + timedelta(hours=1)
    if bucket == "15m":
        return value + timedelta(minutes=15)
    return value + timedelta(days=1)


def bucket_hours(bucket: str) -> float:
    if bucket == "15m":
        return 0.25
    if bucket == "hour":
        return 1
    return 24


def clamp(value: float, lower: float = 0, upper: float = 1) -> float:
    return max(lower, min(upper, value))


def sigmoid(value: float) -> float:
    if value >= 0:
        z = math.exp(-value)
        return 1 / (1 + z)
    z = math.exp(value)
    return z / (1 + z)


def normalized_entropy(values: list[str]) -> float:
    cleaned = [value for value in values if value]
    if not cleaned:
        return 0
    counts = Counter(cleaned)
    if len(counts) == 1:
        return 0
    total = sum(counts.values())
    entropy = -sum((count / total) * math.log(count / total) for count in counts.values())
    return clamp(entropy / math.log(len(counts)))


def engagement_score(values: dict[str, Any]) -> float:
    """Compute a cross-platform engagement score from available metrics."""
    weights = {
        "views": 0.15,
        "view_count": 0.15,
        "likes": 1.0,
        "like_count": 1.0,
        "comments": 4.0,
        "comment_count": 4.0,
        "shares": 6.0,
        "share_count": 6.0,
        "reposts": 6.0,
        "retweets": 6.0,
        "quotes": 5.0,
        "saves": 5.0,
        "favorites_count": 5.0,
        "upvotes": 1.0,
        "score": 1.0,
    }
    score = 0.0
    for key, weight in weights.items():
        raw = values.get(key)
        try:
            score += float(raw or 0) * weight
        except (TypeError, ValueError):
            continue
    return round(score, 4)


def domain_for(url: str | None) -> str | None:
    canonical = canonicalize_url(url)
    if not canonical:
        return None
    domain = urlparse(canonical).netloc.casefold()
    return domain[4:] if domain.startswith("www.") else domain


def words(text: str) -> list[str]:
    return [match.group(0).casefold() for match in WORD_RE.finditer(text)]
