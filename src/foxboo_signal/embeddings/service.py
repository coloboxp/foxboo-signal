"""Embedding cache and semantic search services."""

from __future__ import annotations

from foxboo_signal.normalize.text import text_hash
from foxboo_signal.storage.models import Embedding
from foxboo_signal.storage.repositories import FoxBooRepository

from .providers import EmbeddingProvider, HashEmbeddingProvider, cosine_similarity


def embed_project(
    repo: FoxBooRepository,
    project_id: str,
    *,
    provider: EmbeddingProvider | None = None,
) -> list[Embedding]:
    """Embed all project content items and cache vectors in SQLite."""
    runtime_provider = provider or HashEmbeddingProvider()
    items = repo.list_content_items(project_id)
    existing = {
        embedding.content_item_id: embedding
        for embedding in repo.list_embeddings(
            project_id,
            provider_name=runtime_provider.provider_name,
            model_name=runtime_provider.model_name,
        )
    }
    fresh: list[Embedding] = []
    stale_items = []
    for item in items:
        current_hash = item.text_hash or text_hash(item.body_text)
        cached = existing.get(item.id)
        if (
            cached
            and cached.text_hash == current_hash
            and cached.dimension == runtime_provider.dimension
            and len(cached.vector) == runtime_provider.dimension
        ):
            fresh.append(cached)
        else:
            stale_items.append((item, current_hash))

    if stale_items:
        vectors = runtime_provider.embed_texts([item.body_text for item, _ in stale_items])
        for (item, current_hash), vector in zip(stale_items, vectors, strict=True):
            fresh.append(
                repo.upsert_embedding(
                    project_id=project_id,
                    content_item_id=item.id,
                    provider_name=runtime_provider.provider_name,
                    model_name=runtime_provider.model_name,
                    vector=vector,
                    text_hash=current_hash,
                )
            )
    return sorted(fresh, key=lambda embedding: embedding.content_item_id)


def semantic_search(
    repo: FoxBooRepository,
    project_id: str,
    query: str,
    *,
    provider: EmbeddingProvider | None = None,
    limit: int = 5,
) -> list[dict[str, object]]:
    """Return content items ranked by local embedding similarity."""
    runtime_provider = provider or HashEmbeddingProvider()
    embeddings = embed_project(repo, project_id, provider=runtime_provider)
    query_vector = runtime_provider.embed_texts([query])[0]
    items = {item.id: item for item in repo.list_content_items(project_id)}
    rows = []
    for embedding in embeddings:
        item = items.get(embedding.content_item_id)
        if not item:
            continue
        rows.append(
            {
                "content_item_id": item.id,
                "score": round(cosine_similarity(query_vector, embedding.vector), 6),
                "title": item.title,
                "excerpt": item.body_text[:220],
            }
        )
    return sorted(rows, key=lambda row: row["score"], reverse=True)[:limit]
