"""Local embedding providers and cache services."""

from .providers import EmbeddingProvider, HashEmbeddingProvider, cosine_similarity
from .service import embed_project, semantic_search

__all__ = [
    "EmbeddingProvider",
    "HashEmbeddingProvider",
    "cosine_similarity",
    "embed_project",
    "semantic_search",
]
