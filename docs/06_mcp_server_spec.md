# MCP Server Specification

## Goal

Expose FoxBoo Signal as a local MCP server so Claude Desktop, Claude Code, Codex, and other MCP-compatible clients can run research and creative workflows without copying data manually into chat.

MCP should sit on top of ingested and processed project data. It should not
force clients to reason over raw source blobs. The normal path is import or
collect signals, normalize and process them, then expose status, sources,
content, insights, topics, scores, graph data, and reports as tools and
resources.

## Transport

MVP uses stdio transport because the server runs locally on Mac.

Future: streamable HTTP server for team/shared deployments.

## Server name

`foxboo-signal`

## MCP primitives

### Tools

Tools trigger actions or queries.

### Resources

Resources expose data for context, such as project lists, reports, schemas, and recent insights.

### Prompts

Prompts expose reusable workflows: niche scan, review mining, competitor teardown, weekly radar, creative brief.

## Tool naming convention

`snake_case`, verb-first.

Examples:

```text
create_project
import_csv
collect_youtube
normalize_project
extract_insights
extract_features
run_viral_pipeline
score_opportunities
generate_report
generate_creative_brief
```

## Required tools

See `contracts/mcp_tools.json` for machine-readable contracts.

### Project tools

- `create_project`
- `list_projects`
- `get_project`
- `project_status`

### Import tools

- `import_csv`
- `import_json`
- `import_markdown`
- `import_url_list`

### Collection tools

- `list_source_connections`
- `test_source_connection`
- `collect_webpage`
- `collect_product_page`
- `collect_instagram_graph`
- `collect_instagram_hashtag_media`
- `collect_tiktok_snapshot`
- `collect_tiktok_research`
- `collect_facebook_graph`
- `collect_meta_content_library`
- `collect_x_recent_search`
- `collect_youtube`
- `collect_youtube_comments`
- `collect_reddit`
- `collect_google_trends`

### Processing tools

- `normalize_project`
- `dedupe_project`
- `extract_insights`
- `cluster_topics`
- `build_social_graph`
- `score_opportunities`

### Viral intelligence tools

- `list_provider_adapters`
- `collect_provider_signals`
- `create_watchlist`
- `list_watchlists`
- `create_viral_schedule`
- `list_viral_schedules`
- `run_due_viral_schedules`
- `extract_features`
- `detect_trends`
- `trace_origins`
- `build_propagation_graph`
- `score_viral_trends`
- `run_viral_pipeline`
- `list_trends`
- `get_trend_detail`
- `generate_viral_radar_report`

### Report tools

- `generate_niche_report`
- `generate_review_mining_report`
- `generate_competitor_teardown`
- `generate_weekly_radar`
- `generate_viral_radar_report`
- `generate_creative_brief`
- `export_report`

### Creative tools

- `generate_hook_bank`
- `generate_ugc_scripts`
- `generate_storyboard`
- `generate_media_prompt_pack`

## Resources

```text
foxboo-signal://projects
foxboo-signal://projects/{project_id}
foxboo-signal://projects/{project_id}/sources
foxboo-signal://projects/{project_id}/insights
foxboo-signal://projects/{project_id}/topics
foxboo-signal://projects/{project_id}/scores
foxboo-signal://projects/{project_id}/trends
foxboo-signal://projects/{project_id}/watchlists
foxboo-signal://projects/{project_id}/source-snapshots
foxboo-signal://projects/{project_id}/viral-schedules
foxboo-signal://projects/{project_id}/reports
foxboo-signal://reports/{report_id}
foxboo-signal://source-connections
foxboo-signal://schema/sql
foxboo-signal://schema/mcp-tools
```

## Prompts

```text
niche_opportunity_scan
review_counter_narrative
competitor_ad_teardown
creator_network_map
weekly_growth_radar
creative_brief_from_insights
```

## Tool response shape

Every tool response must include:

```json
{
  "ok": true,
  "job_id": "optional",
  "project_id": "optional",
  "result": {},
  "warnings": [],
  "errors": []
}
```

Important output contracts used by clients:

- `get_project` returns `project` and `counts`.
- `project_status` returns `status`, `counts`, and `recent_jobs`.
- `import_csv`, `import_json`, `import_markdown`, and `import_url_list` return
  `raw_items_created`, `content_items_created`, `skipped_existing`, and
  `errors` so repeated imports are monitorable.
- `collect_tiktok_snapshot` returns `items_created`, `raw_items_created`,
  `content_items_created`, `skipped_existing`, and `errors`. Repeating the same
  manual snapshot should skip known rows, not fail on a database constraint.
- `normalize_project` returns `normalized`, `skipped`, `errors`, and duplicate
  counts stay in `dedupe_project`.
- `dedupe_project` returns `duplicate_groups` and `items_grouped`.
- `extract_insights` honors `insight_types` and `limit`, then returns
  `insights_created`. Read rows through the insights resource.
- `cluster_topics` honors `num_topics`, then returns `topics_created`. Read rows
  through the topics resource.
- `generate_creative_brief` returns `report_id`, the structured `brief`, and a
  honors `insight_ids` and `format`.
- `run_due_viral_schedules` writes graph exports through the MCP export root
  when a schedule asks for GEXF.
- `export_report` returns `report_id`, `path`, and `format`.

If failure:

```json
{
  "ok": false,
  "result": null,
  "warnings": [],
  "errors": [
    {
      "code": "SOURCE_RATE_LIMITED",
      "message": "Reddit collector was rate limited",
      "details": {}
    }
  ]
}
```

## Safety requirements

- Tools that access external URLs must record source URL and fetch metadata.
- Tools must reject `file://`, localhost, private-network URLs unless explicitly allowed in config.
- Public webpage collection validates DNS before fetch, does not follow
  redirects, and validates the response URL again before storing content.
- Tools must not execute shell commands from user-supplied input.
- Tools must not expose secrets in responses.
- MCP source tools read credentials from local `.env`; they must not accept raw
  tokens, passwords, cookies, or browser sessions as tool inputs.
- Tools must return bounded output. Large tables should be stored and returned as resource/report IDs.
- Source snapshot resources do not expose raw resume cursors. They return
  `has_cursor` plus `cursor_fingerprint` so the UI can show continuity without
  leaking tokens or provider cursors.
- Social and paid-provider pull tools do not return raw `next_cursor` values.
  They return `has_next_cursor`, `cursor_fingerprint`, and `snapshot_id` when a
  snapshot was written.
- Prompt packs and Markdown reports treat source text as inert evidence. Prompt
  packs embed evidence as JSON, and Markdown report rendering escapes
  source-derived text.

## Implementation recommendation

Use Python MCP SDK or FastMCP.

The core app should not be inside the MCP handler. MCP handlers should call services from the application layer.

Dashboard-ready summaries should come from the same services. If the UI needs a
summary table, MCP clients probably need the same structured summary too.
