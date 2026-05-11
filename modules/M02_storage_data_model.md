# M02 Storage and Data Model

## Goal

Create local persistence with SQLite baseline and repository layer.

## Deliverables

- DB initialization.
- SQL migrations from `schemas/schema.sql`.
- repositories for projects, sources, raw items, content items, insights, topics, graphs, scores, reports, jobs.
- data models using Pydantic.

## Tasks

1. Implement DB connection helper.
2. Run migrations.
3. Implement ID generation.
4. Implement CRUD for project.
5. Implement insert/query for raw/content items.
6. Implement insert/query for insights/reports/jobs.
7. Add transaction handling.
8. Add tests with temp DB.

## Acceptance criteria

- Can create project.
- Can insert raw item and content item.
- Can insert insight with evidence IDs.
- Can insert report.
- Temp DB tests pass.

## Do not do

- Do not expose DB directly to MCP tools.
