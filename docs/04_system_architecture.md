# System Architecture

## High-level architecture

```text
Inputs
  product URL | keyword | competitor URLs | manual CSV/JSON/MD | YouTube | Reddit | Trends | TikTok snapshots
        |
        v
Collector + Import Layer
        |
        v
Raw Store
        |
        v
Normalization + Dedupe
        |
        v
Content Store
        |
        v
Analytics Layer
  extraction | sentiment | embeddings | topics | claims | risks
        |
        v
Graph Layer
  creators | hashtags | topics | products | brands | claims
        |
        v
Scoring + Strategy Layer
  opportunities | gaps | risks | weekly radar
        |
        v
Creative Layer
  hooks | scripts | briefs | storyboards | prompts
        |
        v
Interfaces
  CLI | MCP server | local dashboard | report exports
```

## Component list

### `foxboo-signal.core`

Configuration, logging, paths, errors, constants, typing helpers.

### `foxboo-signal.llm`

Model provider abstraction. Default provider targets oMLX local endpoints. Includes fake provider for tests.

### `foxboo-signal.storage`

Database setup, migrations, repositories, data access.

### `foxboo-signal.ingest`

Manual imports and URL ingestion.

### `foxboo-signal.collectors`

Source adapters for allowed public data sources.

### `foxboo-signal.normalize`

Content cleaning, canonicalization, language detection, dedupe.

### `foxboo-signal.analytics`

Sentiment, extraction, chunking, LLM structured outputs, topic labeling.

### `foxboo-signal.embeddings`

Embedding provider and vector search abstraction.

### `foxboo-signal.graphs`

NetworkX graph building and metrics.

### `foxboo-signal.strategy`

Scoring, competitor gaps, opportunity ranking, report assembly.

### `foxboo-signal.creative`

Hook/script/storyboard/prompt generation.

### `foxboo-signal.mcp_server`

MCP server exposing tools/resources/prompts.

### `foxboo-signal.cli`

Typer CLI.

### `foxboo-signal.dashboard`

Optional Streamlit/local UI.

### `foxboo-signal.media`

Optional media generation routing.

## Storage architecture

MVP uses local SQLite plus DuckDB/Parquet for analytical tables.

Recommended paths:

```text
~/.foxboo-signal/
  config.toml
  .env
  data/
    foxboo-signal.sqlite
    raw_blobs/
    exports/
    reports/
    cache/
```

Postgres can be added later using the same repository interfaces.

## Runtime architecture on Mac

```text
Claude Desktop / Claude Code / Codex
        |
        | MCP stdio
        v
FoxBoo Signal MCP server
        |
        | Python service calls
        v
FoxBoo Signal modules
        |
        | HTTP localhost
        v
oMLX local model server
```

## Why MCP plus CLI

CLI is deterministic and scriptable. MCP is agent-friendly. Both should call the same service functions so behavior stays consistent.

## Why local-first

The system handles sensitive business research. Local storage plus oMLX reduces external data exposure and keeps costs low.

## Why manual imports matter

Many social platforms restrict API access. Manual CSV/JSON/Markdown imports keep the pipeline useful without breaking rules.
