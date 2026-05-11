# Product Requirements Document

## Version

0.1 implementation PRD

## Owner

Internal team

## Product

FoxBoo Signal

## Problem

Internal marketing/product teams need cheap, repeatable, evidence-backed social and market research. Current workflows are scattered across Perplexity, spreadsheets, social tabs, scraping snippets, LLM chats, and manual reports. The result is slow, inconsistent, and hard to trust.

## Goal

Build a local-first pipeline that collects public signals, extracts insights, scores opportunities, and generates useful strategy/creative outputs through CLI and MCP.

## Success criteria

### MVP success

A user can run this flow locally on Mac:

```text
foxboo-signal scan niche "portable espresso maker" --country US --window 30d
```

or through Claude Desktop:

```text
Run a niche opportunity scan for portable espresso makers. Use YouTube, Reddit, Google Trends, and product/review imports if available. Give me the top 5 opportunities and a hook bank.
```

Expected output:

- at least 100 collected or imported content items when sources are available,
- deduplicated source table,
- topic clusters,
- top pain points,
- top objections,
- competitor gap summary,
- opportunity score table,
- markdown report,
- hook bank and script pack,
- evidence links/item IDs.

### Quality success

- At least 90% of insights in generated reports include evidence IDs.
- No report section contains untraceable factual claims unless marked as assumption.
- All module acceptance tests pass.
- MCP tools return typed JSON.
- The app can run offline after data has been imported and models are available locally.

### Performance success

MVP target on Apple Silicon Mac:

- Import 1,000 items in under 2 minutes.
- Normalize/dedupe 1,000 items in under 2 minutes.
- Generate first report for 1,000 items in under 10 minutes using local inference, depending on model size.
- UI/report browsing should feel interactive for 10,000 stored items.

These are targets, not hard guarantees. oMLX model size and hardware will affect speed.

## Users and permissions

### Local single-user MVP

- One local user.
- Local data directory.
- No account system.
- Secrets in `.env`, macOS keychain integration optional later.

### Team version later

- Postgres.
- Per-project permissions.
- Shared dashboards.
- Audit logs.

## MVP scope

### Must have

- Project creation.
- Manual CSV/JSON/Markdown import.
- Product URL fetch/extract.
- Public webpage scraping where allowed.
- YouTube collection via official API when key is provided.
- Reddit collection via official API when credentials are provided.
- Google Trends collection or manual trend import.
- TikTok Creative Center snapshot import/manual collector.
- Normalization and dedupe.
- LLM extraction with oMLX provider.
- Deterministic fallback extraction for smoke tests.
- Sentiment scoring.
- Embeddings.
- Topic clustering.
- Pain/desire/objection/claim extraction.
- Opportunity scoring.
- Markdown report generation.
- Hook and script generation.
- CLI.
- MCP server with key tools/prompts.
- Basic tests.

### Should have

- Streamlit local dashboard.
- Graph analysis for creators/topics/hashtags.
- Report export as JSON and Markdown.
- CSV export of evidence tables.
- Configurable scoring weights.
- Per-source rate limit settings.

### Could have

- ComfyUI media router.
- Postgres/pgvector mode.
- PDF reports.
- Slack/Telegram alerts.
- Mixpost/Postiz publishing connectors.

### Won't have in MVP

- Full video generation studio.
- Paid ad management.
- Automated social posting.
- Private/profile-level tracking.
- CAPTCHA bypass.
- Proprietary social network firehose scraping.

## Functional requirements

### FR1: Project workspace

Users can create a project with:

- name,
- category,
- country/region,
- target audience,
- brand rules,
- competitors,
- source settings,
- scoring weights.

### FR2: Source collection

System collects or imports content items. Each raw item stores:

- source,
- URL/external ID,
- raw payload,
- fetched/imported timestamp,
- extraction status,
- terms/collection metadata.

### FR3: Normalization

Raw items become content items with:

- title,
- body text,
- author hash or public handle only when needed,
- platform,
- content type,
- published date,
- language,
- engagement metrics,
- URL,
- metadata.

### FR4: Dedupe

The system groups duplicate/near-duplicate items by URL, canonical URL, normalized text hash, and embedding similarity.

### FR5: Extraction

The system extracts:

- pain points,
- desires,
- objections,
- praises,
- missing features,
- purchase triggers,
- competitor claims,
- hook patterns,
- risk flags.

All extractions must include evidence IDs and confidence.

### FR6: Topic analysis

The system clusters content by topic and produces:

- topic label,
- summary,
- sample items,
- sentiment breakdown,
- source distribution,
- trend/recency hints.

### FR7: Graph analysis

The system builds graphs for:

- creator -> hashtag,
- creator -> topic,
- brand -> topic,
- product -> pain point,
- competitor -> claim,
- subreddit/channel -> topic.

The system computes:

- degree centrality,
- betweenness centrality,
- community clusters,
- bridge nodes,
- top edges.

### FR8: Scoring

The system scores opportunities using explainable weighted formulas:

- trend growth,
- engagement velocity,
- pain intensity,
- competitor gap,
- audience fit,
- creative feasibility,
- risk penalty.

### FR9: Reports

The system generates Markdown reports with:

- executive summary,
- methodology,
- source coverage,
- ranked opportunities,
- evidence table,
- risks,
- recommended tests,
- hooks/scripts/briefs.

### FR10: Creative outputs

The system generates:

- hook bank,
- UGC scripts,
- comparison scripts,
- product demo scripts,
- storyboard,
- shot list,
- image prompts,
- video prompts,
- claim guardrails.

### FR11: MCP server

The system exposes tools, resources, and prompts to Claude Desktop and Claude Code.

### FR12: CLI

The system exposes deterministic commands for all major workflows.

## Non-functional requirements

### NFR1: Local-first

The system must run locally on Mac with no cloud services required after setup, except optional source APIs.

### NFR2: oMLX-compatible

The LLM provider must support oMLX through OpenAI-compatible and Anthropic-compatible endpoints.

### NFR3: Free-first

MVP must not require paid SaaS subscriptions.

### NFR4: Traceability

Every report must include evidence references.

### NFR5: Safety

No scraping of private, restricted, login-only, or CAPTCHA-protected data. No unapproved platform access.

### NFR6: Resilience

Source failures should not kill the whole job. Failed sources must be recorded and shown in report coverage.

### NFR7: Testability

Each module must have unit tests and at least one integration or smoke test.

## Acceptance criteria

See `backlog/ACCEPTANCE_MATRIX.md` and module-level specs.
