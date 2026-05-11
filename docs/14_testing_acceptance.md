# Testing and Acceptance Specification

## Test levels

### Unit tests

Each module must include unit tests for pure functions and repositories.

### Integration tests

Use fake/local providers and sample fixture data.

### Smoke tests

Run the complete minimal workflow:

```text
create project
import sample CSV
normalize
dedupe
extract insights with fake provider
cluster topics
score opportunities
generate report
```

### MCP tests

Test tool contracts without requiring Claude Desktop.

### CLI tests

Run CLI commands using temporary data directory.

## Fixtures

Create fixtures under `tests/fixtures/`:

```text
sample_reviews.csv
sample_social_posts.json
sample_product_page.html
sample_competitor_page.html
sample_trends.json
```

## Required acceptance tests by module

### M00

- package imports,
- pytest runs,
- config example loads.

### M01

- fake provider returns valid text,
- JSON helper validates schema,
- invalid JSON repair path tested.

### M02

- migrations run,
- project CRUD works,
- raw/content/insight/report insert works.

### M03

- CSV import creates items,
- JSON import creates items,
- Markdown import creates item,
- bad rows are reported.

### M04

- disabled collector does nothing,
- source error logged,
- URL validation blocks private network URLs.

### M05

- exact duplicate detection,
- fuzzy duplicate detection,
- canonical URL normalization.

### M06

- insight extraction schema validation,
- evidence IDs required,
- prompt injection fixture does not alter system behavior.

### M07

- embeddings generated or faked,
- clustering produces topics,
- topic summaries have sample evidence.

### M08

- graph nodes/edges created,
- centrality results stable on fixture.

### M09

- scoring formula tested,
- report includes evidence table,
- missing source caveats shown.

### M10

- MCP server starts,
- tool list available,
- key tools return typed responses.

### M11

- CLI MVP workflow works.

### M12

- dashboard starts and reads local DB.

### M13

- media prompt pack generated without requiring ComfyUI.

### M14

- clean install test,
- security checklist passes.

### M15

- viral feature extraction stores tags, locations, sounds, creators, URLs, and
  relations,
- trend candidates are created from first-class entities,
- trend observations compute growth, velocity, acceleration, spread, novelty,
  and confidence,
- origin candidates stay evidence-backed and include confidence plus reason,
- propagation graph creates directed nodes and edges,
- viral and pre-viral scores expose components,
- watchlists boost matching candidates and show in score components,
- social pulls, paid provider pulls, and TikTok snapshots write source
  snapshots,
- paid provider adapters normalize common response shapes without live network
  calls in tests,
- local schedules can be created, listed, and run due once,
- CLI, MCP, and dashboard show the same stored M15 data,
- full viral pipeline is job-backed and idempotent.

## Golden reports

Keep sample golden Markdown reports in tests. Do not compare exact full LLM text. Compare required sections, evidence IDs, and schema fields.
