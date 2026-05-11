# Source Research Summary

This file records the outside research used to design FoxBoo Signal.

## Higgsfield feature signals

- Higgsfield Marketing Studio imports products from URL or uploaded images, lets users pick avatars, choose modes such as UGC, Professional, or General, and outputs ad-ready video.
  Source: https://higgsfield.ai/marketing-studio-intro

- Higgsfield Marketing Studio product import extracts product name, description, and images from product URLs; avatars can be reused across campaigns.
  Source: https://higgsfield.ai/marketing-studio-intro

- Higgsfield Skills/MCP connects to Claude, Claude Code, and other MCP-compatible clients; it exposes image/video generation, character training, and asset management.
  Source: https://higgsfield.ai/skills

- Higgsfield Skills page says it exposes 30+ models and supports previous generation history as input for iterative workflows.
  Source: https://higgsfield.ai/skills

## oMLX runtime signals

- oMLX is a macOS-native MLX server for Apple Silicon with paged SSD KV caching, continuous batching, multi-model serving, tool calling, MCP support, and OpenAI/Anthropic-compatible APIs.
  Source: https://omlx.ai/

- oMLX requires Apple Silicon and macOS 15+ per its website.
  Source: https://omlx.ai/

## MCP and agent runtime signals

- MCP local servers extend clients like Claude Desktop with controlled access to local tools/resources.
  Source: https://modelcontextprotocol.io/docs/develop/connect-local-servers

- MCP servers expose tools, resources, and prompts through standardized contracts.
  Sources:
  - https://modelcontextprotocol.io/specification/2025-06-18/server/tools
  - https://modelcontextprotocol.io/specification/2025-06-18/server/resources
  - https://modelcontextprotocol.io/specification/2025-06-18/server/prompts

- Codex supports subagents by default in current releases and stores MCP configuration in `~/.codex/config.toml` or project-scoped `.codex/config.toml`.
  Sources:
  - https://developers.openai.com/codex/subagents
  - https://developers.openai.com/codex/mcp

- Claude Code supports custom project subagents in `.claude/agents/` and can add local stdio MCP servers via `claude mcp add --transport stdio ...`.
  Sources:
  - https://code.claude.com/docs/en/sub-agents
  - https://code.claude.com/docs/en/mcp

## Free/public data source signals

- YouTube Data API projects have a default quota allocation of 10,000 units/day.
  Source: https://developers.google.com/youtube/v3/guides/quota_and_compliance_audits

- Reddit Data API free access has rate limits. Reddit's help article states 100 queries per minute per OAuth client id for eligible free access usage.
  Source: https://support.reddithelp.com/hc/en-us/articles/16160319875092-Reddit-Data-API-Wiki

- Google Trends provides aggregated, anonymized, categorized, sampled search data.
  Sources:
  - https://support.google.com/trends/answer/4365533
  - https://developers.google.com/search/docs/monitor-debug/trends-start

- TikTok Creative Center provides top ads, viral videos, trending hashtags, songs, creators, and videos across regions/verticals.
  Source: https://ads.tiktok.com/business/creativecenter/pc/en

## Open/free tools considered

- Scrapy: high-level Python web crawling framework. In this project it is only
  allowed for public webpage/product-page collection, not social-network
  scraping.
  Source: https://doc.scrapy.org/

- Playwright: browser automation for tests, scripts, and agent workflows across
  Chromium, Firefox, and WebKit. In this project it is not a social-network
  scraping tool.
  Source: https://playwright.dev/

- Crawlee: crawling library for JavaScript/Python. In this project it is only an
  optional public-page research idea; do not use its proxy, browser, or blocking
  features to bypass social-network protections.
  Source: https://crawlee.dev/

- Firecrawl: open-source crawl service producing markdown/JSON/screenshot
  outputs. In this project it is only an optional public-page research idea, not
  a social-network scraping or access-control bypass path.
  Source: https://www.firecrawl.dev/

## Interpretation for FoxBoo Signal

Higgsfield is best treated as inspiration for a workflow shape, not as a target to clone pixel-for-pixel. FoxBoo Signal should implement the analytics and insight-to-creative path first, then add optional media generation later.
