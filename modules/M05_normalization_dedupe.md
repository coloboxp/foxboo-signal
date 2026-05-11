# M05 Normalization and Dedupe

## Goal

Convert raw source content into clean, comparable items.

## Deliverables

- text cleaner.
- URL canonicalizer.
- language detector.
- author hasher.
- exact dedupe.
- fuzzy dedupe.

## Tasks

1. Normalize whitespace and HTML.
2. Canonicalize URLs.
3. Compute text hash.
4. Group exact duplicates.
5. Add fuzzy grouping using text similarity.
6. Persist duplicate group IDs.
7. Add tests.

## Acceptance criteria

- duplicate URLs grouped.
- near-identical text grouped.
- language set when detectable.
- no PII leakage in author hashing tests.
