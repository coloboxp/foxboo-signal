"""Text cleaning, hashing, and light language detection."""

from __future__ import annotations

import hashlib
import html
import re

TAG_RE = re.compile(r"<[^>]+>")
SPACE_RE = re.compile(r"\s+")


def clean_text(value: str | None) -> str:
    if not value:
        return ""
    without_tags = TAG_RE.sub(" ", value)
    decoded = html.unescape(without_tags)
    return SPACE_RE.sub(" ", decoded).strip()


def text_hash(value: str) -> str:
    normalized = clean_text(value).casefold()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def hash_author(author: str | None, *, salt: str) -> str | None:
    if not author:
        return None
    payload = f"{salt}:{author.strip().casefold()}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def detect_language(value: str) -> str | None:
    text = clean_text(value)
    if not text:
        return None
    ascii_ratio = sum(1 for char in text if ord(char) < 128) / max(len(text), 1)
    common_english = {"the", "and", "but", "for", "with", "this", "that", "is", "it"}
    words = {word.casefold() for word in re.findall(r"[A-Za-z]+", text)}
    if ascii_ratio > 0.9 and (words & common_english):
        return "en"
    if ascii_ratio > 0.95:
        return "en"
    return "und"
