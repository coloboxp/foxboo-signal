# Social Library Matrix

Verified on 2026-05-09 with Context7 documentation lookups and `pip index
versions`. This file is a maintainer map, not an approval to turn on live
collectors.

## Rules

- Keep collectors disabled by default. They may run only after credentials,
  approval, rate limits, cursor storage, progress, ETA, mocked tests, and
  source-policy checks are present.
- Prefer official APIs. A Python wrapper can be community-maintained while still
  calling an official API.
- Keep manual imports as the fallback for every restricted or unstable platform.
- Never add login cookies, browser profiles, device IDs, CAPTCHA solvers, or
  private profile URLs.

## Library Status

| Source | API stance | Package | Version floor | Import | Client entrypoint | MCP tools |
|---|---|---:|---:|---|---|---|
| Instagram | Approved Instagram Graph API only | `facebook-business` | `25.0.1` | `facebook_business` | `facebook_business.api.FacebookAdsApi.init` | `collect_instagram_graph`, `collect_instagram_hashtag_media` |
| TikTok | Manual snapshots first, approved Research API later | `httpx` | `0.28.1` | `httpx` | `httpx.Client` | `collect_tiktok_snapshot`, `collect_tiktok_research` |
| Facebook | Approved Graph API or Page access now; Meta Content Library guarded | `facebook-business` | `25.0.1` | `facebook_business` | `facebook_business.api.FacebookAdsApi.init` | `collect_facebook_graph`, `collect_meta_content_library` |
| Twitter/X | Official API only when approved | `tweepy` | `4.16.0` | `tweepy` | `tweepy.Client(bearer_token, wait_on_rate_limit=True)` | `collect_x_recent_search` |
| YouTube | Official Data API | `google-api-python-client` | `2.196.0` | `googleapiclient.discovery` | `build("youtube", "v3", developerKey=...)` | `collect_youtube`, `collect_youtube_comments` |
| Reddit | Official API through wrapper | `praw` | `7.8.1` | `praw` | `praw.Reddit(client_id, client_secret, user_agent)` | `collect_reddit` |
| Google Trends | Unofficial/best-effort plus manual CSV | `pytrends` | `4.9.2` | `pytrends.request` | `TrendReq(...)` | `collect_google_trends` |
| Brandwatch | Paid provider API | `httpx` | `0.28.1` | `httpx` | `httpx.Client` | `list_provider_adapters`, `collect_provider_signals` |
| Talkwalker | Paid provider API | `httpx` | `0.28.1` | `httpx` | `httpx.Client` | `list_provider_adapters`, `collect_provider_signals` |
| Meltwater | Paid provider API | `httpx` | `0.28.1` | `httpx` | `httpx.Client` | `list_provider_adapters`, `collect_provider_signals` |
| Sprinklr | Paid tenant-contract API | `httpx` | `0.28.1` | `httpx` | `httpx.Client` | `list_provider_adapters`, `collect_provider_signals` |
| Brand24 | Paid API or OAuth/MCP contract | `httpx` | `0.28.1` | `httpx` | `httpx.Client` | `list_provider_adapters`, `collect_provider_signals` |

Registry entrypoints: `googleapiclient.discovery.build`, `praw.Reddit`,
`pytrends.request.TrendReq`, `facebook_business.api.FacebookAdsApi.init`,
`httpx.Client`, and `tweepy.Client`.

## Context7 Notes

- Meta Business SDK is the correct Python SDK for the official Instagram and
  Facebook API path. Context7 documents package `facebook-business`, import
  `facebook_business`, and `FacebookAdsApi.init(app_id, app_secret,
  access_token)`. The SDK covers Facebook APIs including Pages, Business
  Manager, and Instagram. It does not make private scraping acceptable.
- Meta Content Library is not treated as a Facebook Page pull. The MCP tool is
  registered, but the live adapter stays guarded until approved endpoint details
  are available.
- Source registry `mcp_tools` are live tools only. Guarded tools stay in
  `guarded_mcp_tools` so the dashboard does not report them as live.
- TikTok has an official `tiktok-business-api-sdk`, but Context7 documents it
  as the TikTok Business API SDK for advertising, campaign, creative, business
  center, and reporting endpoints under `https://business-api.tiktok.com`. That
  is not the default library for organic social research. Use manual snapshots
  now and approved Research API HTTP calls later. Research API jobs must carry
  structured query conditions, bounded `max_count`, `cursor`, `search_id`, and
  `has_more` for resume.
- Tweepy API v2 access uses `tweepy.Client` with a bearer token. Recent search is
  bounded to the recent-search endpoint and supports `max_results` plus
  `next_token` for resumable jobs.
- Google API Python Client is the official discovery-based Google client. The
  expected YouTube path is `googleapiclient.discovery.build("youtube", "v3",
  developerKey=YOUTUBE_API_KEY)` followed by bounded list requests and page-token
  handling.
- PRAW read-only access uses `praw.Reddit(client_id=..., client_secret=...,
  user_agent=...)`. Search should use subreddit listing generators with explicit
  `limit`, `sort`, and `time_filter`.
- Paid provider adapters intentionally use `httpx` instead of private SDKs.
  Brandwatch, Talkwalker, and Meltwater now use their public search/mentions
  endpoint contracts. Keep base URL, endpoint template, method, token, and
  path parameter ids in env so tenant contracts can still be patched without
  changing analytics code. Context7 confirms the current `httpx.Client`
  context-manager pattern for GET/POST, JSON bodies, headers, per-client
  timeout, `raise_for_status()`, and `response.json()`. Sprinklr and Brand24
  stay blocked until the tenant endpoint is configured; a generic `/search`
  value is treated as a placeholder, not a contract.

## Self Setup

The platform setup runbook lives in `docs/21_social_self_setup.md`. It records
the priority order, environment keys, selected Python libraries, and registered
MCP tool names. Keep it patched with this matrix.

## Browser Tool Boundary

`playwright` and `scrapy` are optional collector dependencies for public
webpage and product-page collection only. They are not selected libraries for
Instagram, TikTok, Facebook, or Twitter/X social collection.

## Patch Checklist

When a social library changes, patch these together:

- `pyproject.toml` dependency floor.
- `config/social_sources.example.toml` library metadata, env keys, allowed
  inputs, blocked inputs, MCP tools, and source policy.
- `.env.example` credential and toggle names.
- `contracts/mcp_tools.json` if tool inputs or outputs change.
- `docs/19_social_source_readiness.md`, `docs/21_social_self_setup.md`, and this
  matrix.
- Tests in `tests/test_runtime_config.py`.
