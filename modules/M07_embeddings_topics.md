# M07 Embeddings and Topics

## Goal

Add semantic search and topic clustering.

## Deliverables

- embedding provider abstraction.
- sentence-transformers fallback.
- oMLX embedding support if endpoint exists.
- vector storage baseline.
- topic clustering.
- topic labels and summaries.

## Tasks

1. Implement embedding provider.
2. Store embeddings in local cache/table or parquet.
3. Implement clustering baseline.
4. Add BERTopic optional path.
5. Generate topic labels using LLM/fallback.
6. Store topics with item IDs.
7. Add tests with fake embeddings.

## Acceptance criteria

- clustering works on fixture data.
- topics have labels, sample evidence, item IDs.
- tests do not require downloaded model unless marked integration.
