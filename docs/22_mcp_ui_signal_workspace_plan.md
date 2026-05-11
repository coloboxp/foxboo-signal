# MCP And UI Signal Workspace Plan

This note tracks the next product direction. It exists because the project can
easily drift into disconnected tools if the data path, MCP path, and UI path are
not tied together.

## Current Decision

FoxBoo Signal should first ingest and process source data. MCP and the UI should
then work from the processed local store, not from loose raw files or copied
chat context.

The core flow is:

```text
allowed imports and collectors
  -> raw items
  -> normalized content items
  -> dedupe
  -> insights, topics, embeddings, viral features, graph, scores
  -> reports, UI views, MCP resources, and creative packs
```

This is the right order because MCP clients need structured data and stable
resource IDs. If the MCP server only fetches raw links, the agent still has to
do too much hidden reasoning. If the database already contains evidence-backed
insights, scores, topics, source links, and reports, MCP can answer and act with
traceable evidence.

## Product Shape

The target is not to clone Higgsfield. The useful pattern to keep is the
workspace shape:

- source and product inputs are visible,
- imported signals are visible,
- analysis is inspectable,
- creative outputs stay connected to evidence,
- the user can move from signal to insight to brief without losing source links.

The local UI should feel like an operating console for research signals. It
should show what was collected, what was processed, what is strong, what is weak,
and what still needs proof.

## MCP Role

MCP should expose actions and resources over the same data model used by CLI and
UI.

Important MCP behavior:

- create projects,
- import or collect allowed sources,
- run processing steps,
- read project status,
- read sources, content, insights, topics, scores, reports, and graph data,
- generate reports and creative packs,
- always return evidence IDs and bounded output,
- never accept raw secrets or unsafe source inputs.

The MCP server should not become a second application. It should stay a thin
contract layer over typed services.

## UI Role

The UI should show the processed database in a way that is easier to scan than
raw JSON.

It includes a source connections page, but that page must not collect social
network usernames, passwords, browser sessions, or cookies. It can save
allowlisted official API settings to ignored local `.env`, show missing local
credential names, link setup docs, and report collector readiness. Actual
pulling goes through the reviewed job-backed collector service or manual
imports.

Required UI views:

- source connections and credential status without secret values,
- source pull controls with job id, progress, ETA, warnings, and last cursor,
- overview metrics and recent jobs,
- source coverage and compliance notes,
- evidence links,
- content table with platform/source/date filters later,
- insight table grouped by type,
- evidence browser for each insight,
- topic keyword cloud,
- topic sample evidence,
- viral radar with trend metrics, origin trail, and propagation graph status,
- opportunity score table with components,
- report preview and Markdown export,
- graph nodes and edges,
- later: richer graph visualization and dashboard screenshots.

The first proper UI pass is still Streamlit. A polished web app can come later
after the local data model and workflows settle.

## Tracking Rules

Keep these files updated together:

- `TODO.md` for work status.
- `README.md` for user-facing workflow and setup.
- `docs/12_dashboard_ui.md` for dashboard scope.
- `docs/06_mcp_server_spec.md` for MCP resources and tools.
- `contracts/mcp_tools.json` when tool inputs or outputs change.
- Tests for every changed UI or MCP behavior.

Every long-running collector or processing job must stay resumable,
monitorable, and visible through status/progress fields.

## Next Implementation Track

1. Improve the Streamlit dashboard into a signal workspace over existing data.
2. Add source connection status for approved APIs without handling raw passwords.
3. Add job-backed source pulls shared by dashboard, CLI, and MCP.
4. Add stronger project status resources for MCP clients.
5. Add UI filters for platform, source, content type, insight type, and claim
   risk.
6. Add graph visualization and export controls.
7. Add dashboard smoke screenshots once the local UI stabilizes.
8. Keep M15 viral radar outputs available through CLI, MCP, and dashboard over
   the same local database.
