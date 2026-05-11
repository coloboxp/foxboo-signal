# Viral Intelligence Pipeline

M15 turns collected or imported social items into a viral radar. It is built
after ingestion because MCP, CLI, and the dashboard need stable local records,
not loose links or chat-only notes.

## What It Does

The pipeline works on stored project data:

```text
content items
  -> feature extraction
  -> trend candidates
  -> time-window observations
  -> origin candidates
  -> propagation graph
  -> viral and pre-viral scores
  -> viral radar report, MCP resources, CLI, and dashboard
```

It does not claim global truth. A platform API may hide old, private, deleted,
restricted, or rate-limited posts. Origin means earliest known evidence in the
local dataset unless native relation fields prove a stronger link.

## Stored Signals

M15 stores these fields as first-class data:

- tags, hashtags, mentions, phrases, URLs, and domains,
- creator hash and optional public creator label,
- platform, content type, media type, and format,
- country, location name, and optional coordinates,
- sound or music IDs, sound names, and duration,
- engagement score and raw engagement metrics,
- native relation hints such as reply, quote, repost, duet, and stitch,
- trend candidates, observations, origin candidates, and checkpoints.

Raw source payloads still stay in `raw_items`. The viral tables make the data
queryable without reparsing every raw payload.

## Math

Engagement is normalized across platforms:

```text
engagement =
  views * 0.15
+ likes * 1
+ comments * 4
+ shares * 6
+ reposts * 6
+ saves * 5
+ upvotes * 1
```

Trend windows can use `15m`, `hour`, or `day` buckets. The current CLI and MCP
default is `day`.

Growth uses the current bucket against previous buckets:

```text
growth_z = (current_count - baseline_mean) / max(baseline_std, 1)
growth_score = sigmoid(growth_z)
```

Velocity and acceleration:

```text
mention_velocity = mentions / bucket_hours
engagement_velocity = engagement / bucket_hours
acceleration = mention_velocity_now - mention_velocity_previous
```

Spread uses normalized entropy across platforms, creators, and countries.
Novelty is high when a candidate has little previous local history:

```text
novelty = 1 / (1 + prior_mentions)
```

Viral score:

```text
viral =
  0.25 * engagement_velocity
+ 0.20 * mention_velocity
+ 0.15 * acceleration
+ 0.15 * spread
+ 0.10 * graph_centrality
+ 0.10 * sustainedness
+ 0.05 * confidence
- risk_penalty
```

Pre-viral score:

```text
pre_viral =
  0.25 * growth
+ 0.20 * acceleration
+ 0.15 * novelty
+ 0.15 * source_spread
+ 0.10 * creator_spread
+ 0.10 * bridge_amplification
+ 0.05 * geo_spread
- risk_penalty
```

The first implementation uses a graph proxy from creator and source spread.
Future richer graph visualization can replace that proxy with centrality from
the propagation graph.

## Interfaces

CLI:

```bash
foxboo-signal viral run PROJECT_ID --graph-out exports/viral.gexf --json
foxboo-signal viral features PROJECT_ID --json
foxboo-signal viral trends PROJECT_ID --bucket day --json
foxboo-signal viral origins PROJECT_ID --json
foxboo-signal viral graph PROJECT_ID --graph-out exports/viral.gexf --json
foxboo-signal viral score PROJECT_ID --json
foxboo-signal viral report PROJECT_ID --json
```

MCP tools:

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

Dashboard:

- paid provider readiness,
- watchlists,
- source snapshots,
- local scheduler controls,
- Viral Radar table,
- origin trail,
- trend observations,
- viral job monitor.

## Source Limits

The source priority stays:

1. Instagram
2. TikTok
3. Facebook
4. Twitter/X
5. YouTube, Reddit, and Google Trends as support sources

Current access rules still apply. Instagram and Facebook use approved Meta
Graph API paths. TikTok uses manual snapshots or approved Research API calls.
X uses approved API access through Tweepy. No private scraping, login cookies,
browser sessions, CAPTCHA tools, or private profile URLs are allowed.

Paid social-listening provider adapters are ready for the top five provider
paths:

1. Brandwatch
2. Talkwalker
3. Meltwater
4. Sprinklr
5. Brand24

The adapter shape is provider-neutral: `text`, `url`, `author`,
`published_at`, `platform`, `engagement`, tags, location, language, sentiment,
provider id, raw payload, and collected time. Brandwatch is implemented against
the public Consumer Research mentions endpoint. Talkwalker is implemented
against the public Search API results endpoint and switches to the project
endpoint when `TALKWALKER_PROJECT_ID` exists. Meltwater is implemented against
the public Listening search mentions endpoint with `{saved_search_id}` mapped
to `MELTWATER_SAVED_SEARCH_ID`. Sprinklr and Brand24 still need
tenant-specific endpoint paths before live use because the public pages do not
publish a universal listening search endpoint. Generic `/search` placeholders
stay blocked and do not count as configured.

Provider pulls are job-backed and write `source_snapshots`. Social pulls and
manual TikTok snapshots also write snapshots. Each snapshot stores source name,
platform, snapshot type, item count, window, cursor, and metadata.

Local schedules are stored in `viral_schedules`. They are not a hidden daemon:
cron, launchd, MCP, or the dashboard can call `run_due_viral_schedules` once,
and every due run creates a normal `viral_pipeline` job with progress, ETA, and
checkpoints.

## Tests

The M15 test fixture is `tests/fixtures/viral_social_items.json`. It includes
tags, locations, sound IDs, creators, engagement, timestamps, and a native
relation hint.

Required verification:

```bash
.venv/bin/python -m pytest -q tests/test_viral_intelligence.py
.venv/bin/python -m pytest -q tests/test_provider_adapters.py tests/test_viral_controls.py
.venv/bin/python -m pytest -q tests/test_cli.py tests/test_mcp_server.py tests/test_dashboard.py
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check src tests
```
