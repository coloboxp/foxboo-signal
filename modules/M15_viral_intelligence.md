# M15 Viral Intelligence

## Goal

Turn stored social and market items into a viral radar. The module must extract
features, detect trends, trace origins, build propagation graphs, score viral
and pre-viral signals, and expose the results through CLI, MCP, dashboard, and
reports.

## Required work

- Add first-class viral storage for item features, entities, relations, trend
  candidates, observations, origins, and checkpoints.
- Add watchlists, source snapshots, local schedules, and paid provider adapter
  shells for Brandwatch, Talkwalker, Meltwater, Sprinklr, and Brand24.
- Extract tags, mentions, creators, locations, URLs, domains, sounds, media
  fields, engagement, timestamps, and native relation hints.
- Generate candidates from tags, sounds, URLs, domains, locations, countries,
  creators, and repeated phrases.
- Compute mention velocity, engagement velocity, acceleration, growth, spread,
  novelty, and confidence.
- Trace origins honestly as earliest observed, probable origin, or proven
  relation origin.
- Build a directed propagation graph with NetworkX.
- Score `viral` and `pre_viral` targets with visible components.
- Add `foxboo-signal viral ...` commands.
- Add MCP tools from `contracts/mcp_tools.json`.
- Add dashboard viral radar tables, provider readiness, watchlists, snapshots,
  and schedule controls.
- Keep README, TODO, MCP docs, data model docs, scoring docs, and testing docs
  updated.

## Acceptance

- `tests/test_viral_intelligence.py` passes.
- CLI viral workflow passes with a temp DB.
- MCP contract and viral tools pass with a temp DB.
- Dashboard fake Streamlit smoke test includes the Viral Radar tab.
- Provider adapter, watchlist, snapshot, and scheduler tests pass.
- Full `pytest -q` and `ruff check src tests` pass.

## Safety

- No social scraping, browser sessions, cookies, CAPTCHA tools, or private URLs.
- No global origin claims without proof.
- No live network calls in tests.
