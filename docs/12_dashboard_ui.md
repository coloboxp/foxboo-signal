# Dashboard and UI Specification

## MVP UI choice

Use Streamlit first because it is fast to build and runs locally. A more
polished web UI can come later.

The dashboard should not be a separate product path. It should read the same
processed SQLite data that CLI and MCP use. The important order is ingest first,
process second, display third.

## Pages

### 0. Source connections

Shows:

- source priority,
- official access path,
- selected Python library,
- configured local credential names,
- missing local credential names,
- live MCP tools,
- guarded MCP tools,
- policy notes.
- local setup forms for allowlisted API keys and source flags.
- local setup forms for paid provider API keys, endpoint templates, feature
  flags, and tenant path parameters.

Rules:

- do not collect social-network passwords,
- do not collect browser cookies or session tokens,
- do not show secret values,
- reject secret-shaped source pull text before storing job input,
- save approved API settings only to ignored local `.env`,
- save paid provider settings only through allowlisted keys, never through MCP,
- use official OAuth/API credentials or manual import paths only.

### 0.1 Pull data

Shows:

- selected project,
- source selector,
- query or keyword,
- max results,
- optional resume cursor,
- pull result with job id, warnings, errors, and last cursor,
- analyze-now action after pulls.

Rules:

- use the shared collector orchestration service,
- create a job for every pull attempt,
- show progress, ETA, status, and warnings through stored job fields,
- do not run live network calls when required credentials or feature flags are
  missing.

### 1. Project list

Shows:

- project name,
- category,
- country,
- item counts,
- insight counts,
- latest report,
- last updated.

Actions:

- create project,
- open project,
- delete project.

### 2. Project overview

Shows:

- source coverage,
- pipeline status,
- latest scores,
- recent jobs,
- caveats.
- top keyword cloud.

### 3. Source items

Shows:

- content items table,
- filters by platform/source/type/date,
- duplicate groups,
- raw item link,
- source URL.

### 4. Insights

Shows:

- pains,
- desires,
- objections,
- claims,
- risks,
- hook patterns.

Each insight must show evidence IDs and clickable source URLs if available.

### 5. Topics

Shows:

- topic labels,
- summaries,
- keywords,
- source distribution,
- sample evidence.

### 6. Graphs

Shows:

- graph type selector,
- top nodes,
- communities,
- bridge nodes,
- export to GraphML/GEXF.

### 7. Viral radar

Shows:

- paid provider readiness for Brandwatch, Talkwalker, Meltwater, Sprinklr, and
  Brand24,
- watchlist scope for hashtags, creators, sounds, locations, URLs, and
  keywords,
- recent source snapshots with item count and cursor,
- local schedule rows and a run-due control,
- trend candidates,
- viral and pre-viral scores,
- latest observations,
- origin candidates,
- propagation graph status,
- recent viral jobs.

### 8. Scores

Shows:

- opportunity score table,
- score components,
- explanation,
- risk penalties.

### 9. Reports

Shows:

- markdown report preview,
- export buttons,
- evidence table.

### 10. Creative outputs

Shows:

- hook bank,
- scripts,
- storyboard,
- media prompt pack,
- claim guardrails.

## UI rules

- Never hide source caveats.
- Never show unsupported claims without proof-needed warning.
- Let users inspect evidence from every insight.
- Show failed sources in reports and dashboard.
- Keep source links close to insights, topics, and scores.
- Do not ask the user to reason over raw JSON when a table or summary is better.

## Current implementation

The current Streamlit dashboard includes:

- overview metrics,
- source connection status without secret values,
- local source setup forms for allowlisted API settings,
- local paid provider setup forms for allowlisted endpoint and credential
  settings,
- source pull controls backed by jobs,
- source, platform, content type, insight type, claim risk, and text filters,
- source and evidence-link tables,
- content rows,
- insight rows with evidence expanders,
- topic keyword cloud,
- viral radar tab with origin trail and trend observation tables,
- score table,
- report preview and Markdown download,
- graph node and edge tables.

Next UI work should add richer graph visualization, dashboard screenshots, and
clearer progress views for long-running jobs.
