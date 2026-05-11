"""Normalization and dedupe helpers."""

from .service import normalize_project
from .text import clean_text, hash_author, text_hash
from .url import canonicalize_url

__all__ = ["canonicalize_url", "clean_text", "hash_author", "normalize_project", "text_hash"]
