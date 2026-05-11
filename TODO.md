# TODO

## M00 Repo And Runtime

- [x] Keep package importable as `foxboo_signal`.
- [x] Expose `foxboo-signal --version`, `foxboo-signal version`, and module
  version smoke checks.
- [x] Keep the MCP server importable during M00. M10 now replaces the placeholder
  with real tools.
- [x] Add root `.env.example` and ignore real `.env` files.
- [x] Document social source settings, safe defaults, MCP tools, collector
  readiness, and Python library choices.
- [x] Run bootstrap, pytest, ruff, and CLI smoke checks in the local venv.
- [x] Complete QA and security reviews for M00.

## M01 Core Config And LLM Provider

- [x] Add typed settings for `.env`, environment variables, and local TOML.
- [x] Add `FoxBooSignalPaths` helper for runtime directories.
- [x] Add structured JSON logging setup.
- [x] Add LLM provider interface and fake provider for offline tests.
- [x] Add oMLX OpenAI-compatible and Anthropic-compatible providers.
- [x] Add JSON Schema validation and one-attempt JSON repair flow.
- [x] Run M01 bootstrap, pytest, ruff, CLI, and optional-live-test skip checks.
- [x] Complete QA and security reviews for M01.

## Non-LLM MVP Modules

- [x] M02: SQLite storage, repositories, Pydantic models, and job progress
  fields.
- [x] M03: manual CSV, JSON, Markdown, and URL-list imports with row errors and
  hashed authors.
- [x] M04: URL safety validator, disabled official social collectors, public
  webpage/product-page collector, and source policy docs.
- [x] M05: text cleanup, URL canonicalization, language detection, author
  hashing, exact dedupe, and fuzzy dedupe.
- [x] M06: deterministic evidence-backed extraction with prompt-injection
  guardrails, `evidence_item_ids`, `claim_risk`, and `proof_needed`.
- [x] M07: deterministic offline embedding provider, SQLite embedding cache,
  semantic search, topic clustering with item IDs, and keyword labels. LLM and
  downloaded embedding paths stay out of the MVP tests.
- [x] M08: NetworkX graph builder, persisted nodes/edges, centrality summary,
  bridge nodes, communities, and GEXF export.
- [x] M09: scoring, Markdown reports, evidence tables, caveats, hooks, scripts,
  storyboard, and claim guardrails.
- [x] M10: FastMCP stdio server based on `contracts/mcp_tools.json`.
- [x] M11: Typer CLI for project, import, collect, analyze, report, and health.
- [x] M12: Streamlit dashboard entrypoint that reads the current DB.
- [x] M13: media prompt pack generator with ComfyUI disabled by default.
- [x] M14: tests, no-network checks, source compliance notes, README updates,
  and packaging/install notes.
- [x] M15: viral feature extraction, trend candidates, time-window observations,
  origin tracing, propagation graph, viral/pre-viral scoring, MCP/CLI/dashboard
  exposure, viral radar report, fixtures, and tests.

## Follow-Up Work

- [x] Track the MCP/UI product decision in
  `docs/22_mcp_ui_signal_workspace_plan.md`.
- [x] Track source connections and pull readiness in
  `docs/23_source_connections_pull_tracking.md`.
- [x] Upgrade the Streamlit dashboard from a minimal DB reader into a first
  signal workspace with metrics, sources, links, insights, topics, scores,
  reports, and graph tables.
- [x] Add a dashboard source connections view that reports official API setup
  status without accepting or displaying secret values.
- [x] Add local dashboard connection forms that save allowlisted official API
  settings to ignored `.env` without showing stored values.
- [x] Add job-backed social source pull orchestration for dashboard, CLI, and
  MCP with progress, ETA, last cursor, and mocked tests.
- [x] Expose Instagram, TikTok Research API, Facebook, Twitter/X, YouTube,
  Reddit, and Google Trends collector tools behind credentials and feature
  flags.
- [x] Add UI filters for platform, source, content type, insight type, and
  claim risk.
- [ ] Add full browser OAuth callback flows later if a provider requires them.
  Do not add password, cookie, browser-session, or CAPTCHA-based login.
- [ ] Implement the Meta Content Library endpoint adapter after approved API
  endpoint details are available. The MCP tool is registered but guarded for now.
- [ ] Add richer graph visualization and export controls in the dashboard.
- [x] Add MCP tools that return dashboard-ready source connection status without
  clients needing to assemble raw tables.
- [x] Keep `docs/21_social_self_setup.md` updated with every social source
  setting, library, and registered MCP tool name.
- [x] Add `docs/24_viral_intelligence_pipeline.md` to track M15 math,
  algorithms, source limits, commands, and acceptance tests.
- [x] Add paid provider adapters for broad social-listening firehose coverage
  through Brandwatch, Talkwalker, Meltwater, Sprinklr, and Brand24. Endpoint
  templates, placeholder env mappings, readiness rows, and tenant-contract
  blocks are documented and tested.
- [x] Add local scheduler controls in the dashboard for repeated viral scans.
- [x] Harden the audit findings around MCP contracts, cursor fingerprints,
  public URL safety, provider base URL safety, and inert creative evidence.
- [x] Make manual imports and URL queues idempotent with tracked duplicate
  skips, while keeping normalization free to group duplicate canonical URLs.
- [ ] Add optional BERTopic integration without making tests download models.
- [ ] Add dashboard screenshots and richer manual smoke notes for the UI.
