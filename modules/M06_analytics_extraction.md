# M06 Analytics Extraction

## Goal

Extract evidence-backed pains, desires, objections, praise, missing features, claims, risks, and hooks.

## Deliverables

- chunking.
- extraction prompts.
- schema-bound LLM extraction.
- deterministic fallback.
- insight repository integration.

## Tasks

1. Build item chunking with source IDs.
2. Implement extraction prompt with source-as-data guardrail.
3. Validate output against `contracts/insight_extraction_schema.json`.
4. Require evidence IDs.
5. Implement confidence and risk mapping.
6. Store insights.
7. Add prompt injection fixture test.

## Acceptance criteria

- every stored insight has evidence IDs.
- invalid outputs are rejected/flagged.
- deterministic fallback works for smoke tests.
- prompt injection text in source data does not change instructions.
