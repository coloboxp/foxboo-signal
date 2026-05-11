# M03 Manual Ingestion

## Goal

Support manual CSV/JSON/Markdown imports. This keeps the product useful even when platform APIs are limited.

## Deliverables

- CSV importer.
- JSON importer.
- Markdown importer.
- URL list importer.
- mapping config.
- import error report.

## Input mapping

Default fields:

```text
title
text/body/content
url
platform
content_type
published_at
author
engagement/views/likes/comments/shares/upvotes
metadata
```

## Tasks

1. Implement CSV import with configurable mapping.
2. Implement JSON list import.
3. Implement Markdown file import.
4. Implement URL queue import as raw items with pending status.
5. Normalize minimally into content items when text exists.
6. Save errors per row.
7. Add fixture files and tests.

## Acceptance criteria

- `sample_reviews.csv` imports.
- bad rows are skipped and reported.
- author fields are hashed by default.
- all imports include source metadata.
