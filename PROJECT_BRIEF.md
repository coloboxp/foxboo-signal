# FoxBoo Signal Project Brief

## One-liner

FoxBoo Signal is a local-first research and creative intelligence workbench for marketing teams: it mines public product, review, trend, and social signals, then generates evidence-backed opportunity reports, competitor teardowns, creative briefs, hooks, scripts, and media prompts.

## Why build it

Higgsfield packages product URL import, avatars, UGC/professional ad workflows, model routing, history, and agent-facing MCP/CLI tools into a creative studio. We do not need to clone its polished media generation first. We need the useful internal engine: analytics, social research, review mining, opportunity scoring, and structured creative outputs.

## First useful release

A Mac user can run this locally, ask Claude Desktop or Claude Code to run a `niche_opportunity_scan`, give it a keyword/product URL/competitor list, and receive:

- collected source items,
- pain points and objections,
- topic clusters,
- competitor gaps,
- ranked opportunity scores,
- a markdown report,
- hooks and UGC scripts,
- traceable evidence links.

## Main interfaces

- CLI for deterministic local jobs.
- MCP server for Claude Desktop and Claude Code.
- Optional dashboard for browsing projects, insights, graphs, and reports.

## Preferred runtime

- Apple Silicon Mac.
- Python 3.11+.
- oMLX for local model serving via OpenAI-compatible and/or Anthropic-compatible endpoints.
- Local SQLite/DuckDB for MVP, Postgres optional later.

## Build strategy

Build in modules. Each module must have tests, acceptance criteria, and stable contracts before the next module depends on it.
