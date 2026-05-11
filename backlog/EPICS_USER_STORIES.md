# Epics and User Stories

## Epic E1: Local runtime

As a user, I want FoxBoo Signal to run locally on my Mac so that I can keep research data private and avoid SaaS costs.

Stories:

- E1-S1: Create local project directory and config.
- E1-S2: Configure oMLX endpoint.
- E1-S3: Run health check.
- E1-S4: Use fake model provider for tests.

## Epic E2: Ingestion

As a researcher, I want to import CSV/JSON/Markdown data so that I can use manually collected sources.

Stories:

- E2-S1: Import reviews CSV.
- E2-S2: Import social post JSON.
- E2-S3: Import markdown notes.
- E2-S4: Import URL list.

## Epic E3: Public source collection

As a researcher, I want to collect allowed public data from official APIs and public pages.

Stories:

- E3-S1: Collect product page.
- E3-S2: Collect YouTube videos.
- E3-S3: Collect YouTube comments.
- E3-S4: Collect Reddit posts/comments.
- E3-S5: Import Google Trends data.
- E3-S6: Import TikTok Creative Center snapshot.

## Epic E4: Analytics

As a strategist, I want pain points, objections, topics, and sentiment extracted from source content.

Stories:

- E4-S1: Extract pain points.
- E4-S2: Extract objections.
- E4-S3: Extract desires.
- E4-S4: Extract competitor claims.
- E4-S5: Cluster topics.
- E4-S6: Summarize topic evidence.

## Epic E5: Social graph research

As an analyst, I want graph maps of creators, hashtags, topics, and brands.

Stories:

- E5-S1: Build creator-hashtag graph.
- E5-S2: Build brand-topic graph.
- E5-S3: Compute centrality.
- E5-S4: Detect communities.
- E5-S5: Export graph.

## Epic E6: Strategy and reports

As a growth lead, I want ranked opportunities and reports.

Stories:

- E6-S1: Score insights.
- E6-S2: Score opportunities.
- E6-S3: Generate niche report.
- E6-S4: Generate review mining report.
- E6-S5: Generate competitor teardown.
- E6-S6: Generate weekly radar.

## Epic E7: Creative outputs

As a creative lead, I want hooks, scripts, and storyboards based on evidence.

Stories:

- E7-S1: Generate hook bank.
- E7-S2: Generate UGC scripts.
- E7-S3: Generate storyboard.
- E7-S4: Generate media prompt pack.
- E7-S5: Generate claim guardrails.

## Epic E8: Agent interface

As a Claude Desktop/Claude Code user, I want to run FoxBoo Signal through MCP.

Stories:

- E8-S1: Start MCP server.
- E8-S2: List tools.
- E8-S3: Run scan from Claude Desktop.
- E8-S4: Run scan from Claude Code.

## Epic E9: CLI and dashboard

As a local user, I want terminal and UI access.

Stories:

- E9-S1: CLI project commands.
- E9-S2: CLI import/analyze/report.
- E9-S3: Dashboard project browser.
- E9-S4: Dashboard evidence browser.
