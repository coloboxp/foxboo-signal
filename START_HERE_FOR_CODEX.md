# START HERE FOR CODEX

You are implementing FoxBoo Signal, a local-first poor man's Higgsfield-style analytics and creative intelligence pipeline.

Do not start coding randomly. Follow the modules in order.

## Required implementation order

1. `modules/M00_repo_runtime.md`
2. `modules/M01_core_config_llm.md`
3. `modules/M02_storage_data_model.md`
4. `modules/M03_ingestion_imports.md`
5. `modules/M04_collectors_public_sources.md`
6. `modules/M05_normalization_dedupe.md`
7. `modules/M06_analytics_extraction.md`
8. `modules/M07_embeddings_topics.md`
9. `modules/M08_graph_research.md`
10. `modules/M09_scoring_strategy_reports.md`
11. `modules/M10_mcp_server.md`
12. `modules/M11_cli.md`
13. `modules/M12_dashboard.md`
14. `modules/M13_media_router_optional.md`
15. `modules/M14_quality_security_packaging.md`
16. `modules/M15_viral_intelligence.md`

## Codex subagents

Use the suggested subagents in `.codex/agents/`:

- `product_architect`
- `data_engineer`
- `collector_engineer`
- `analytics_engineer`
- `graph_engineer`
- `mcp_engineer`
- `qa_engineer`
- `security_reviewer`
- `docs_writer`

When starting a module, first ask the relevant subagent to inspect the module spec and return implementation notes. Then implement. Then ask `qa_engineer` and `security_reviewer` to review.

## Claude Code subagents

Claude Code users can use `.claude/agents/`. Project subagents are checked into this repo so the team can share them.

## Hard constraints

- Use typed schemas everywhere.
- Do not store secrets in repo.
- Do not scrape private, login-only, CAPTCHA-protected, or access-controlled content.
- Do not pretend TikTok/X/Instagram provide free unrestricted data. They do not.
- Prefer official APIs where available.
- Support manual imports when APIs are unavailable or blocked.
- Every generated insight must include `evidence_item_ids`.
- Every generated claim must include `claim_risk` and `proof_needed`.
- Default to local inference through oMLX.
- No paid dependency should be required for MVP.

## First command to run after unzipping

```bash
bash scripts/bootstrap_mac.sh
```

This script is intentionally conservative. It creates the local Python environment and installs the project once code exists.

## What to build first

Implement the smallest working path:

```text
manual CSV/Markdown import
  -> normalize
  -> extract pains/desires/objections with oMLX or deterministic fallback
  -> score insights
  -> generate markdown report
  -> expose through CLI
```

Only after this works should you add social collectors and MCP.
