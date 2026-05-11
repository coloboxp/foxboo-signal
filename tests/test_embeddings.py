from __future__ import annotations

from pathlib import Path

from foxboo_signal.embeddings import HashEmbeddingProvider, cosine_similarity, embed_project, semantic_search
from foxboo_signal.embeddings.providers import EmbeddingProvider
from foxboo_signal.storage.db import connect, init_db
from foxboo_signal.storage.repositories import FoxBooRepository


def _repo(tmp_path: Path) -> FoxBooRepository:
    connection = connect(tmp_path / "embeddings.sqlite3")
    init_db(connection)
    return FoxBooRepository(connection)


class CountingEmbeddingProvider(EmbeddingProvider):
    provider_name = "counting"
    model_name = "counting-v1-d4"
    dimension = 4

    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        self.calls.append(texts)
        return [[float(len(text)), 1.0, 0.0, 0.0] for text in texts]


def test_hash_embedding_provider_is_deterministic_and_normalized() -> None:
    provider = HashEmbeddingProvider(dimension=16)

    first = provider.embed_texts(["battery travel coffee"])[0]
    second = provider.embed_texts(["battery travel coffee"])[0]

    assert first == second
    assert len(first) == 16
    assert provider.model_name == "hashing-v1-d16"
    assert round(cosine_similarity(first, first), 6) == 1


def test_embed_project_writes_cache_metadata_and_upserts(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    project = repo.create_project("Embeddings")
    source = repo.get_or_create_source(project.id, "manual")
    repo.insert_content_item(
        project_id=project.id,
        source_id=source.id,
        title="Battery",
        body_text="Battery dies too fast on travel days.",
    )
    repo.insert_content_item(
        project_id=project.id,
        source_id=source.id,
        title="Cleaning",
        body_text="Easy to clean after coffee spills.",
    )

    first = embed_project(repo, project.id, provider=HashEmbeddingProvider(dimension=16))
    second = embed_project(repo, project.id, provider=HashEmbeddingProvider(dimension=16))

    assert len(first) == 2
    assert len(second) == 2
    assert repo.project_counts(project.id)["embeddings"] == 2
    assert first[0].provider_name == "local_hash"
    assert first[0].model_name == "hashing-v1-d16"
    assert first[0].dimension == 16
    assert first[0].text_hash


def test_embed_project_uses_cache_for_unchanged_items(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    project = repo.create_project("Embeddings")
    repo.insert_content_item(project_id=project.id, body_text="Battery dies too fast.")
    provider = CountingEmbeddingProvider()

    embed_project(repo, project.id, provider=provider)
    embed_project(repo, project.id, provider=provider)

    assert provider.calls == [["Battery dies too fast."]]


def test_semantic_search_refreshes_missing_cache_rows(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    project = repo.create_project("Embeddings")
    provider = CountingEmbeddingProvider()
    repo.insert_content_item(project_id=project.id, title="First", body_text="Battery travel.")
    embed_project(repo, project.id, provider=provider)
    repo.insert_content_item(project_id=project.id, title="Second", body_text="Coffee cleaning.")

    semantic_search(repo, project.id, "coffee", provider=provider, limit=2)

    assert provider.calls == [["Battery travel."], ["Coffee cleaning."], ["coffee"]]
    assert repo.project_counts(project.id)["embeddings"] == 2


def test_semantic_search_populates_missing_cache_and_respects_limit(tmp_path: Path) -> None:
    repo = _repo(tmp_path)
    project = repo.create_project("Embeddings")
    source = repo.get_or_create_source(project.id, "manual")
    repo.insert_content_item(
        project_id=project.id,
        source_id=source.id,
        title="Battery",
        body_text="Battery dies too fast on travel days.",
    )
    repo.insert_content_item(
        project_id=project.id,
        source_id=source.id,
        title="Cleaning",
        body_text="Easy to clean after coffee spills.",
    )

    results = semantic_search(
        repo,
        project.id,
        "battery travel",
        provider=HashEmbeddingProvider(dimension=16),
        limit=1,
    )

    assert len(results) == 1
    assert repo.project_counts(project.id)["embeddings"] == 2
    assert results[0]["title"] == "Battery"
