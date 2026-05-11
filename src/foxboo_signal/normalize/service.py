"""Project-level normalization and dedupe service."""

from __future__ import annotations

from difflib import SequenceMatcher
from typing import Any

from foxboo_signal.storage.repositories import FoxBooRepository

from .text import clean_text, detect_language, text_hash
from .url import canonicalize_url


def normalize_project(repo: FoxBooRepository, project_id: str, *, limit: int | None = None) -> dict[str, int]:
    items = repo.list_content_items(project_id)
    if limit is not None:
        items = items[:limit]
    exact_groups: dict[str, str] = {}
    normalized = 0
    duplicates = 0

    cleaned_by_id: dict[str, str] = {}
    group_by_id: dict[str, str] = {}
    for item in items:
        cleaned = clean_text(item.body_text)
        cleaned_by_id[item.id] = cleaned
        canonical_url = canonicalize_url(item.url)
        item_hash = text_hash(cleaned)
        group_key = canonical_url or item_hash
        if group_key in exact_groups:
            group_id = exact_groups[group_key]
            duplicates += 1
        else:
            group_id = f"dup_{len(exact_groups) + 1}"
            exact_groups[group_key] = group_id
        group_by_id[item.id] = group_id
        repo.update_content_item_normalization(
            item.id,
            body_text=cleaned,
            canonical_url=canonical_url,
            language=detect_language(cleaned),
            duplicate_group_id=group_id,
            text_hash=item_hash,
        )
        normalized += 1

    fuzzy_duplicates = _apply_fuzzy_groups(repo, items, cleaned_by_id, group_by_id)
    return {
        "normalized": normalized,
        "duplicate_groups": len(set(group_by_id.values())),
        "duplicates": duplicates + fuzzy_duplicates,
    }


def _apply_fuzzy_groups(
    repo: FoxBooRepository,
    items: list[Any],
    cleaned_by_id: dict[str, str],
    group_by_id: dict[str, str],
    *,
    threshold: float = 0.92,
) -> int:
    fuzzy_count = 0
    for index, left in enumerate(items):
        for right in items[index + 1 :]:
            if group_by_id[left.id] == group_by_id[right.id]:
                continue
            ratio = SequenceMatcher(
                None,
                cleaned_by_id.get(left.id, left.body_text).casefold(),
                cleaned_by_id.get(right.id, right.body_text).casefold(),
            ).ratio()
            if ratio >= threshold:
                target_group = group_by_id[left.id]
                old_group = group_by_id[right.id]
                for candidate in items:
                    if group_by_id[candidate.id] == old_group:
                        repo.update_content_item_normalization(candidate.id, duplicate_group_id=target_group)
                        group_by_id[candidate.id] = target_group
                        fuzzy_count += 1
    return fuzzy_count
