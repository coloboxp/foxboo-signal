# Social Self Setup

This guide is for turning on social sources later without guessing which Python
library, setting, or MCP tool name belongs to each platform. Keep source
switches off until credentials, approval, rate limits, and policy are clear.
The collectors are job-backed and tested with mocked clients, but live API use
still depends on your own approved access.

## Common Setup

Install the optional source libraries only when you work on collectors:

```bash
.venv/bin/python -m pip install -e ".[collectors,x]"
```

Copy the environment template and keep real values out of Git:

```bash
cp .env.example .env
```

Use `config/social_sources.example.toml` as the source registry. The priority
order is:

1. Instagram
2. TikTok
3. Facebook
4. Twitter/X
5. YouTube, Reddit, and Google Trends as support sources

The implemented MCP social tools are:

- `list_source_connections`
- `test_source_connection`
- `collect_instagram_graph`
- `collect_instagram_hashtag_media`
- `collect_tiktok_snapshot`
- `collect_tiktok_research`
- `collect_facebook_graph`
- `collect_meta_content_library` (registered guard; live adapter still pending)
- `collect_x_recent_search`
- `collect_youtube`
- `collect_youtube_comments`
- `collect_reddit`
- `collect_google_trends`

They read credentials from local `.env`. MCP tool inputs do not accept raw
tokens or secrets.

## Instagram Priority 1

Use `facebook-business>=25.0.1`. The package import is `facebook_business`.
Context7 documents this SDK as the Meta Business SDK for Facebook APIs,
including Pages, Business Manager, and Instagram. The setup pattern is:

```python
from facebook_business.api import FacebookAdsApi

FacebookAdsApi.init(
    app_id=meta_app_id,
    app_secret=meta_app_secret,
    access_token=meta_graph_access_token,
)
```

Environment keys:

- `FOXBOO_SIGNAL_ENABLE_INSTAGRAM_GRAPH=false`
- `META_APP_ID=`
- `META_APP_SECRET=`
- `META_GRAPH_ACCESS_TOKEN=`
- `INSTAGRAM_BUSINESS_ACCOUNT_ID=`
- `INSTAGRAM_HASHTAG_IDS=`

Self-setup checklist:

1. Create or choose a Meta developer app.
2. Connect an Instagram business or creator account to the right Facebook Page.
3. Request only the Instagram Graph API permissions the collector needs.
4. Store app id, app secret, token, business account id, and optional hashtag ids
   in `.env`.
5. Set `FOXBOO_SIGNAL_ENABLE_INSTAGRAM_GRAPH=true` only when the project is
   approved to pull. Missing setup returns a failed job with a clear warning and
   makes no API call.

Do not use private Instagram scraping packages, login cookies, browser profiles,
personal passwords, or private profile URLs.

## TikTok Priority 2

Use `httpx>=0.28.1` for approved TikTok Research API HTTP calls. The safest
ready path is still manual Creative Center or Research API snapshot import
through `collect_tiktok_snapshot`.

Context7 found `tiktok-business-api-sdk`, but that SDK targets TikTok Business
API advertising, campaign, creative, and reporting endpoints. It is not the
right default for organic social research or Research API snapshots.

Environment keys:

- `FOXBOO_SIGNAL_ENABLE_TIKTOK_SNAPSHOT_IMPORT=false`
- `FOXBOO_SIGNAL_ENABLE_TIKTOK_RESEARCH=false`
- `TIKTOK_SNAPSHOT_DIR=./data/imports/tiktok`
- `TIKTOK_RESEARCH_CLIENT_KEY=`
- `TIKTOK_RESEARCH_CLIENT_SECRET=`
- `TIKTOK_RESEARCH_DEFAULT_FIELDS=id,create_time,username,region_code,video_description,like_count,comment_count,share_count,view_count,music_id,hashtag_names,effect_ids,playlist_id,voice_to_text,favorites_count,video_duration,video_mention_list`
- `TIKTOK_RESEARCH_DEFAULT_MAX_COUNT=100`
- `TIKTOK_RESEARCH_DEFAULT_REGION_CODES=US`

Self-setup checklist:

1. Start with manual Creative Center exports or approved Research API snapshots.
2. Place local snapshots under `TIKTOK_SNAPSHOT_DIR` or pass a payload to the
   MCP snapshot tool.
3. Add Research API client key and secret only after approval.
4. Generate a client access token at runtime from the TikTok OAuth token
   endpoint. Do not commit or pass the token through MCP tool input.
5. Use structured query conditions with `field_name`, `operation`, and
   `field_values`; set `start_date`, `end_date`, and `max_count`.
6. The Research API collector stores the returned cursor in the job output so a
   later run can resume.
7. Keep `region_code`, `hashtag_names`, `music_id`, engagement counts, duration,
   and mention fields when access allows them. M15 uses these fields for viral
   features, locations, sounds, velocity, and origin analysis.

Do not use unofficial TikTok scraping libraries, session tokens, device ids,
CAPTCHA solvers, or browser profiles.

## Facebook Priority 3

Use `facebook-business>=25.0.1`, the same official Meta SDK as Instagram. The
entrypoint is `facebook_business.api.FacebookAdsApi.init`. Use it for approved
Graph API, Page, or Business work only. Meta Content Library is tracked as a
separate guarded tool until the approved endpoint adapter is implemented.

Environment keys:

- `FOXBOO_SIGNAL_ENABLE_FACEBOOK_GRAPH=false`
- `FOXBOO_SIGNAL_ENABLE_META_CONTENT_LIBRARY=false`
- `META_APP_ID=`
- `META_APP_SECRET=`
- `META_GRAPH_ACCESS_TOKEN=`
- `META_CONTENT_LIBRARY_ACCESS_TOKEN=`
- `FACEBOOK_PAGE_IDS=`

Self-setup checklist:

1. Confirm the project has permission to access the Page or Graph API endpoint.
2. Store Page ids and tokens in `.env`.
3. Add only fields that are needed for the report evidence.
4. Keep private groups, private profiles, login flows, and page scraping out of
   scope.
5. Set `FOXBOO_SIGNAL_ENABLE_FACEBOOK_GRAPH=true` or
   `FOXBOO_SIGNAL_ENABLE_META_CONTENT_LIBRARY=true` only after access is
   approved. The Content Library flag will still return a guarded job until the
   live adapter exists.

## Twitter/X Priority 4

Use `tweepy>=4.16.0`. Context7 documents API v2 access through `tweepy.Client`,
including `wait_on_rate_limit` and `search_recent_tweets` with `next_token`.

```python
import tweepy

client = tweepy.Client(
    bearer_token=x_bearer_token,
    wait_on_rate_limit=True,
)
response = client.search_recent_tweets(
    query,
    max_results=100,
    next_token=next_token,
)
```

Environment keys:

- `FOXBOO_SIGNAL_ENABLE_X_API=false`
- `X_BEARER_TOKEN=`
- `X_DEFAULT_QUERY=`
- `X_DEFAULT_MAX_RESULTS=50`

Self-setup checklist:

1. Confirm the X API tier allows the needed endpoint and volume.
2. Store only the bearer token in `.env`.
3. Persist `next_token` and stop cleanly at the configured result limit.
4. Use manual import when access is not approved or costs are not acceptable.
5. Set `FOXBOO_SIGNAL_ENABLE_X_API=true` only after the project has approved API
   access.

Do not use login cookies, browser sessions, private DM access, or account
password flows.

## Other Ready Sources

YouTube uses `google-api-python-client>=2.196.0` with
`googleapiclient.discovery.build("youtube", "v3", developerKey=...)`.

Reddit uses `praw>=7.8.1` with `praw.Reddit(client_id=..., client_secret=...,
user_agent=...)` in read-only mode.

Google Trends uses `pytrends>=4.9.2`, but it is unofficial. Manual CSV export
must stay supported because Google can block or change this path.

`playwright` and `scrapy` are available only for public webpage and product-page
collection. They are not social-network scraping libraries for this project.

## Paid Provider Adapters

The paid provider layer uses `httpx>=0.28.1` and a small REST adapter registry.
This is easier to patch than depending on private SDKs because enterprise
provider contracts often change endpoint paths by tenant.

Supported adapter ids:

- `brandwatch`
- `talkwalker`
- `meltwater`
- `sprinklr`
- `brand24`

Environment keys:

- `FOXBOO_SIGNAL_ENABLE_PROVIDER_BRANDWATCH=false`
- `BRANDWATCH_API_BASE_URL=https://api.brandwatch.com`
- `BRANDWATCH_ACCESS_TOKEN=`
- `BRANDWATCH_SEARCH_ENDPOINT=/projects/{project_id}/data/mentions`
- `BRANDWATCH_SEARCH_METHOD=GET`
- `BRANDWATCH_PROJECT_ID=`
- `BRANDWATCH_QUERY_ID=`
- `BRANDWATCH_QUERY_GROUP_ID=`
- `BRANDWATCH_DEFAULT_WINDOW_DAYS=7`
- `BRANDWATCH_DEFAULT_PAGE=0`
- `BRANDWATCH_ORDER_BY=date`
- `BRANDWATCH_ORDER_DIRECTION=desc`
- `FOXBOO_SIGNAL_ENABLE_PROVIDER_TALKWALKER=false`
- `TALKWALKER_API_BASE_URL=https://api.talkwalker.com`
- `TALKWALKER_ACCESS_TOKEN=`
- `TALKWALKER_SEARCH_ENDPOINT=`
- `TALKWALKER_SEARCH_METHOD=GET`
- `TALKWALKER_PROJECT_ID=`
- `TALKWALKER_TOPIC_ID=`
- `TALKWALKER_FILTER_ID=`
- `TALKWALKER_CHANNEL_ID=`
- `TALKWALKER_PANEL_ID=`
- `TALKWALKER_DATASET_ID=`
- `TALKWALKER_TIME_RANGE=30d`
- `TALKWALKER_SORT_BY=trending_score`
- `TALKWALKER_SORT_ORDER=desc`
- `TALKWALKER_HIGHLIGHT=false`
- `FOXBOO_SIGNAL_ENABLE_PROVIDER_MELTWATER=false`
- `MELTWATER_API_BASE_URL=https://api.meltwater.com`
- `MELTWATER_ACCESS_TOKEN=`
- `MELTWATER_SEARCH_ENDPOINT=/v3/search/{saved_search_id}`
- `MELTWATER_SEARCH_METHOD=POST`
- `MELTWATER_SAVED_SEARCH_ID=`
- `MELTWATER_DEFAULT_WINDOW_DAYS=7`
- `MELTWATER_DEFAULT_PAGE=1`
- `MELTWATER_TEMPLATE=api.json`
- `MELTWATER_SORT_BY=date`
- `MELTWATER_SORT_ORDER=desc`
- `MELTWATER_SOURCES=`
- `MELTWATER_LANGUAGES=`
- `MELTWATER_COUNTRIES=`
- `MELTWATER_SENTIMENTS=`
- `MELTWATER_KEYWORDS=`
- `MELTWATER_FILTER_SET_ID=`
- `FOXBOO_SIGNAL_ENABLE_PROVIDER_SPRINKLR=false`
- `SPRINKLR_API_BASE_URL=`
- `SPRINKLR_ACCESS_TOKEN=`
- `SPRINKLR_SEARCH_ENDPOINT=`
- `SPRINKLR_SEARCH_METHOD=GET`
- `SPRINKLR_ENVIRONMENT=`
- `SPRINKLR_TOPIC_ID=`
- `SPRINKLR_REPORT_ID=`
- `FOXBOO_SIGNAL_ENABLE_PROVIDER_BRAND24=false`
- `BRAND24_API_BASE_URL=`
- `BRAND24_ACCESS_TOKEN=`
- `BRAND24_SEARCH_ENDPOINT=`
- `BRAND24_SEARCH_METHOD=GET`
- `BRAND24_PROJECT_ID=`
- `BRAND24_QUERY_ID=`

Self-setup checklist:

1. Brandwatch uses the public Consumer Research mentions contract:
   `/projects/{project_id}/data/mentions` with `queryId` or `queryGroupId`,
   `startDate`, `endDate`, `pageSize`, and `page`.
2. Talkwalker uses the public Search API contract:
   `/api/v1/search/results` or `/api/v1/search/p/{project_id}/results` with
   `access_token`, `q`, `hpp`, `offset`, `sort_by`, and `sort_order`.
3. Meltwater uses the public Listening search contract:
   `POST /v3/search/{saved_search_id}` with `apikey`, `start`, `end`, `page`,
   `page_size`, sorting, timezone, and `api.json` template.
4. Sprinklr and Brand24 require the exact tenant API endpoint path from the
   vendor contract before live use. Set `*_SEARCH_ENDPOINT` once received.
   You can use placeholders such as `{project_id}`, `{query_id}`, `{env}`,
   `{topic_id}`, or `{report_id}` only when the matching env key is set.
5. Adapter readiness reports `blocked_missing_endpoint_contract` when Sprinklr
   or Brand24 has credentials but no tenant endpoint. It reports unresolved
   placeholders before making any network call.
6. Store secrets only in `.env`. The local dashboard can save allowlisted
   provider settings to `.env`, but MCP tool inputs still never accept tokens.
7. Use `foxboo-signal viral provider list --json` before live collection.
8. Use `foxboo-signal viral provider collect PROJECT_ID PROVIDER --query "..."
   --json` only after the provider status is configured.

Provider readiness statuses:

| Status | Meaning | Action |
|---|---|---|
| `configured` | Required keys, endpoint template, placeholders, and feature flag are ready. | Live provider pull can run. |
| `configured_pending_enable` | Credentials and endpoint are ready, but the feature flag is off. | Enable the provider flag only after approval. |
| `blocked_missing_endpoint_contract` | Tenant provider has no real endpoint contract or still uses a generic placeholder like `/search`. | Add the vendor contract endpoint first. |
| `partial` | Some required keys or endpoint placeholders are missing. | Fill the listed missing keys. |
| `not_configured` | No usable local setup exists. | Start with `.env` and this guide. |

Provider pulls normalize text, URL, author, publish time, platform,
engagement, tags, location, language, sentiment, provider id, and raw payload.
They also write source snapshots with cursor and item count. Sprinklr and
Brand24 need tenant contract details before live use because their public docs
do not expose enough endpoint detail for a safe universal endpoint.

Patch `src/foxboo_signal/collectors/providers/adapters.py`,
`tests/test_provider_adapters.py`, `pyproject.toml`, `.env.example`,
`config/social_sources.example.toml`, `contracts/mcp_tools.json`, this file,
and `docs/19_social_source_readiness.md` together when a provider or source
contract changes.
