# Incremental Module Roadmap

## Module map

```text
M00 Repo/runtime
M01 Core config + LLM provider
M02 Storage/data model
M03 Manual ingestion
M04 Public source collectors
M05 Normalization + dedupe
M06 Analytics extraction
M07 Embeddings + topics
M08 Social graph research
M09 Scoring + reports + strategy
M10 MCP server
M11 CLI
M12 Dashboard
M13 Optional media router
M14 Quality/security/packaging
```

## M00 Repo/runtime

Create the project skeleton, Python environment, packaging, basic tests, and local directories.

Deliverables:

- `pyproject.toml`
- package under `src/foxboo-signal`
- `tests/`
- config loader stub
- test runner
- bootstrap script

Exit criteria:

- `pytest` runs.
- package imports.
- no runtime secrets required.

## M01 Core config + LLM provider

Build local config, environment, and model provider abstraction.

Deliverables:

- settings model,
- oMLX OpenAI-compatible provider,
- optional Anthropic-compatible provider,
- JSON generation helper,
- retry/timeouts,
- deterministic fake provider for tests.

Exit criteria:

- can call `/v1/chat/completions` style endpoint when configured,
- tests do not require live oMLX,
- structured JSON extraction helper validates output.

## M02 Storage/data model

Create local database and repositories.

Deliverables:

- SQLite/DuckDB MVP mode,
- migrations,
- repositories for projects, raw items, content items, insights, topics, reports, jobs,
- JSON schema validation.

Exit criteria:

- can create project,
- can insert raw item,
- can normalize into content item,
- can store insight/report.

## M03 Manual ingestion

Manual imports are critical because many platforms restrict APIs.

Deliverables:

- CSV import,
- JSON import,
- Markdown import,
- URL list import,
- source metadata mapping,
- import report.

Exit criteria:

- 100 sample rows import into raw/content items,
- errors are captured without killing whole import.

## M04 Public source collectors

Add collectors with compliance controls.

Deliverables:

- webpage/product collector,
- review-page collector template,
- YouTube API collector,
- Reddit API collector,
- Google Trends/manual trend collector,
- TikTok Creative Center snapshot/manual collector,
- rate limiter,
- robots/terms notes per source,
- source failure logging.

Exit criteria:

- collectors can be disabled individually,
- source errors are recorded,
- no protected access bypass logic exists.

## M05 Normalization + dedupe

Turn raw source data into comparable content items.

Deliverables:

- text cleaning,
- language detection,
- URL canonicalization,
- item typing,
- author hashing,
- exact dedupe,
- fuzzy text dedupe.

Exit criteria:

- duplicate URLs group correctly,
- same text with whitespace differences groups correctly,
- normalized content items are queryable.

## M06 Analytics extraction

Extract pains, desires, objections, claims, and hooks.

Deliverables:

- chunking,
- prompt templates,
- schema-bound extraction,
- evidence IDs,
- confidence scoring,
- claim risk classification,
- deterministic fallback.

Exit criteria:

- extractions validate against schema,
- every insight has evidence IDs,
- failed LLM calls are recoverable.

## M07 Embeddings + topics

Add semantic search and topic clustering.

Deliverables:

- deterministic local hash embeddings for the non-LLM MVP,
- optional sentence-transformers or oMLX embeddings only as later integration paths,
- SQLite embedding cache with provider/model/dimension metadata,
- topic clustering,
- topic labels,
- cluster summaries,
- topic trend summaries.

Exit criteria:

- can cluster 500 content items,
- topics include sample evidence,
- embedding provider/model/dimension can be configured or swapped.

## M08 Social graph research

Build network research layer.

Deliverables:

- graph builder,
- node/edge schema,
- centrality metrics,
- communities,
- bridge nodes,
- graph export.

Exit criteria:

- can build a topic/creator/hashtag graph from sample data,
- graph summary appears in report.

## M09 Scoring + strategy reports

Rank opportunities and produce reports.

Deliverables:

- scoring formulas,
- configurable weights,
- report generator,
- niche scan report,
- review mining report,
- competitor teardown,
- weekly radar,
- creative brief generator.

Exit criteria:

- reports include evidence table,
- opportunity scores include explanation,
- output is Markdown and JSON.

## M10 MCP server

Expose tools, resources, and prompts.

Deliverables:

- stdio MCP server,
- tools from `contracts/mcp_tools.json`,
- resources for projects/reports,
- prompts from prompt catalog,
- config examples for Claude Desktop and Claude Code.

Exit criteria:

- Claude Desktop can list FoxBoo Signal tools,
- Claude Code can call a local stdio server,
- MCP tools return typed JSON.

## M11 CLI

Expose deterministic workflows through terminal.

Deliverables:

- Typer CLI,
- commands for project, import, collect, analyze, report, mcp,
- JSON output option,
- human-readable output option.

Exit criteria:

- a user can run the MVP flow without Claude.

## M12 Dashboard

Local browse/report UI.

Deliverables:

- Streamlit MVP or simple FastAPI UI,
- project browser,
- source coverage,
- insight browser,
- topic clusters,
- graph view/export,
- report view.

Exit criteria:

- user can inspect evidence behind insights.

## M13 Optional media router

Connect creative briefs to image/video tools.

Deliverables:

- ComfyUI queue connector,
- prompt pack export,
- generation job tracking,
- asset library stubs.

Exit criteria:

- no media generation required for core reports,
- media router can be disabled entirely.

## M14 Quality/security/packaging

Harden product.

Deliverables:

- full test suite,
- prompt injection safeguards,
- source compliance checks,
- package docs,
- runbooks,
- release checklist.

Exit criteria:

- installation works on a clean Mac,
- no secrets in repo,
- security review passes.

## M15 Viral intelligence

Detect and explain viral and pre-viral signals from stored evidence.

Deliverables:

- feature extraction for tags, creators, sounds, locations, URLs, engagement,
  and native relations,
- trend candidates and time-window observations,
- origin candidates with confidence and caveats,
- directed propagation graph,
- viral and pre-viral scores,
- CLI, MCP, dashboard, and viral radar report.

Exit criteria:

- full M15 fixture workflow passes without live network calls,
- origins do not claim global truth without proof,
- pipeline jobs are resumable and show progress plus ETA.
