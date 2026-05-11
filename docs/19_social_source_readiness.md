# Social Source Readiness

This note keeps social source choices in one place. The current MVP supports
manual imports, URL safety checks, public webpage collection, MCP tool
contracts, dashboard connection status, and job-backed social pulls. Official
social collectors stay disabled by default and only run when credentials,
feature flags, and source approval are configured.

## Rules

- Keep every social source disabled by default.
- Prefer official APIs.
- Use manual imports when an API is unavailable, paid, restricted, or unstable.
- Do not use login cookies, private pages, CAPTCHA bypass, or browser profiles.
- Store credentials in `.env`, not in Git.
- Long collector jobs must be resumable and show progress, ETA, and last cursor.
- Tests must mock HTTP and never call real social networks.

## Source Matrix

| Source | MVP stance | Python library | MCP tool |
|---|---|---|---|
| Instagram | Approved Instagram Graph API only | `facebook-business` | `collect_instagram_graph`, `collect_instagram_hashtag_media` |
| TikTok | Manual Creative Center or approved Research API snapshots only | `httpx` | `collect_tiktok_snapshot`, `collect_tiktok_research` |
| Facebook | Approved Graph API or Page access now; Meta Content Library guarded | `facebook-business` | `collect_facebook_graph`, `collect_meta_content_library` |
| Twitter/X | Official API only after approved access exists | `tweepy` | `collect_x_recent_search` |
| YouTube | Official Data API credentials required | `google-api-python-client` | `collect_youtube`, `collect_youtube_comments` |
| Reddit | Official read-only API credentials required | `praw` | `collect_reddit` |
| Google Trends | `pytrends` best-effort or manual CSV import | `pytrends` | `collect_google_trends` |

The registry also stores this order in `priority.source_order`, so tests can
catch accidental drift.

## Runtime Files

- `.env.example` lists runtime flags and credentials.
- `config/social_sources.example.toml` lists platform-specific parameters,
  blocked inputs, package groups, Python imports, library choices, and MCP tool
  names. `mcp_tools` means live tools, while `guarded_mcp_tools` means a
  registered contract that intentionally does not run yet.
- `contracts/mcp_tools.json` names all MCP tools now exposed by
  `foxboo_signal.mcp_server`.
- `docs/20_social_library_matrix.md` records the Context7/PyPI-checked library
  choices, imports, entrypoints, and version floors.
- `docs/21_social_self_setup.md` records the platform self-setup checklist,
  environment keys, registered tool names, and selected libraries.
- `pyproject.toml` keeps heavier social libraries in optional dependency groups.
  The base install only includes the MCP SDK and NetworkX because they are part
  of the non-LLM MVP workflow.

## Maintainer Patch Points

When a social source changes, patch these places together:

| Change | File |
|---|---|
| Add or rename credentials and toggles | `.env.example` |
| Change source parameters, blocked inputs, library, package group, or MCP tools | `config/social_sources.example.toml` |
| Add or upgrade Python packages | `pyproject.toml` |
| Add or change MCP tool names, input fields, outputs, and safety constraints | `contracts/mcp_tools.json` |
| Explain platform policy, fallback path, or support status | `docs/19_social_source_readiness.md` and `README.md` |
| Explain local setup steps | `docs/21_social_self_setup.md` |
| Implement or change official API collection | M04 collector modules and tests |
| Expose or change tools to clients | `contracts/mcp_tools.json`, `src/foxboo_signal/mcp_server.py`, tests |

## Library Map

| Source | Package group | Python package | Import name | Future patch target |
|---|---|---|---|---|
| Instagram | `collectors` | `facebook-business>=25.0.1` | `facebook_business` | Approved Instagram Graph API collector |
| TikTok | `collectors` | `httpx>=0.28.1` | `httpx` | Manual snapshot import or approved Research API |
| Facebook | `collectors` | `facebook-business>=25.0.1` | `facebook_business` | Approved Graph API, Page, or Content Library collector |
| Twitter/X | `x` | `tweepy>=4.16.0` | `tweepy` | Recent-search integration |
| YouTube | `collectors` | `google-api-python-client>=2.196.0` | `googleapiclient.discovery` | API key collector and comments collector |
| Reddit | `collectors` | `praw>=7.8.1` | `praw` | Read-only search and optional comments |
| Google Trends | `collectors` | `pytrends>=4.9.2` | `pytrends.request` | Best-effort trends fetch with CSV fallback |

`playwright` and `scrapy` are in the collectors dependency group only for
public webpage and product-page collection. They are not approved social-network
scraping tools.

## MCP Readiness

The social MCP tools are named where they matter:

| Tool | Source | Module | Current state |
|---|---|---|---|
| `collect_webpage` | Public web | M04/M10 | Implemented with URL safety, HTTPS only, no redirects |
| `collect_product_page` | Public web | M04/M10 | Implemented with simple product-page text extraction |
| `list_source_connections` | Source registry | M04/M10 | Implemented, redacted, no secret values |
| `test_source_connection` | Source registry | M04/M10 | Implemented, checks local setup without social login |
| `collect_youtube` | YouTube | M04/M10 | Job-backed, requires enabled official API credentials |
| `collect_youtube_comments` | YouTube | M04/M10 | Job-backed, requires enabled official API credentials |
| `collect_reddit` | Reddit | M04/M10 | Job-backed, requires enabled read-only API credentials |
| `collect_google_trends` | Google Trends | M04/M10 | Job-backed best-effort; use CSV import if blocked |
| `collect_tiktok_snapshot` | TikTok | M04/M10 | Exposed as manual CSV, JSON, or Markdown snapshot import |
| `collect_instagram_graph` | Instagram | M04/M10 | Job-backed, requires approved Graph API setup |
| `collect_instagram_hashtag_media` | Instagram | M04/M10 | Job-backed, requires approved Graph API setup |
| `collect_tiktok_research` | TikTok | M04/M10 | Job-backed, requires approved Research API setup |
| `collect_facebook_graph` | Facebook | M04/M10 | Job-backed, requires approved Graph API setup |
| `collect_meta_content_library` | Facebook | M04/M10 | Registered and guarded; needs approved endpoint adapter before live use |
| `collect_x_recent_search` | Twitter/X | M04/M10 | Job-backed, requires approved X API setup |

The MCP server loads tools from typed app services, not directly from config
files. Tool inputs follow the path, URL, payload, and secret constraints in
`contracts/mcp_tools.json`. Missing setup returns a job-backed warning and does
not make a live network call.

CLI, dashboard, and MCP source pulls share the same service guard. Secret-shaped
queries, cursors, and source parameters are rejected before network access, and
job status output redacts historical secret-shaped inputs.

## Platform Notes

Instagram is the first priority. Use the official Meta Business SDK
(`facebook-business`, import `facebook_business`) for approved Instagram Graph
API work. Do not use private scraping packages or account sessions.

TikTok is the second priority. Current support is manual snapshot import.
Approved Research API work must use client key and secret to obtain a client
access token, send structured query conditions, bound `max_count`, and persist
`cursor`, `search_id`, and `has_more` for resume.

Facebook is the third priority. Use the same official Meta Business SDK for
approved Graph API and Page work. Meta Content Library is tracked as a separate
tool, but live collection is guarded until the approved endpoint adapter is
implemented. Do not scrape pages, groups, or private profiles.

Twitter/X is the fourth priority. Use Tweepy for approved API v2 access and
persist `next_token` for resumable recent-search jobs. Keep manual import as the
fallback when API access or cost is not acceptable.

YouTube uses the official Data API. Google documents that API requests consume
quota, so future collectors must track quota-related failures and stop cleanly.

Reddit should start with PRAW read-only access. That path needs a client id,
client secret, and user agent. Do not add username/password flows for MVP.

Google Trends has no stable official API for this use case. `pytrends` is useful
but unofficial, so manual CSV export must stay supported.

Paid provider adapters are now ready for Brandwatch, Talkwalker, Meltwater,
Sprinklr, and Brand24 through a provider-neutral `httpx` layer. Brandwatch uses
the public Consumer Research mentions endpoint. Talkwalker uses the public
Search API results endpoint, or project results endpoint when a project id is
set. Meltwater uses the public Listening search mentions endpoint. Sprinklr and
Brand24 need tenant contract details for exact endpoint paths before live use.
Their readiness rows stay blocked with `blocked_missing_endpoint_contract`
until `*_SEARCH_ENDPOINT` is configured. Endpoint templates may use mapped
placeholders such as `{project_id}`, `{saved_search_id}`, `{query_id}`, `{env}`,
`{topic_id}`, or `{report_id}`. Unresolved placeholders fail before any HTTP
client is created. All provider tokens stay in `.env`; MCP and dashboard calls
only pass provider, query, bounds, and cursor for pulls. The local dashboard
settings form can save allowlisted provider credentials and endpoint templates
to ignored `.env` without displaying stored values.

## Source Links

- Instagram Platform: https://developers.facebook.com/docs/instagram-platform/
- Meta Graph API: https://developers.facebook.com/docs/graph-api/
- YouTube Data API: https://developers.google.com/youtube/v3/getting-started
- Reddit API reference: https://www.reddit.com/dev/api/
- Google Trends CSV export: https://support.google.com/trends/answer/4365538
- TikTok Research API: https://developers.tiktok.com/doc/research-api-get-started/
- Meta Content Library announcement: https://about.fb.com/news/2023/11/new-tools-to-support-independent-research/
- X API rate limits: https://docs.x.com/x-api/fundamentals/rate-limits
- Brandwatch retrieving mentions: https://developers.brandwatch.com/docs/retrieving-mentions
- Talkwalker Search API reference: https://developer.talkwalker.com/api/search-api/retrieve-documents-from-global-index
- Meltwater Listening search mentions: https://developer.meltwater.com/docs/meltwater-api/listening/searching-mentions/
- Sprinklr APIs: https://www.sprinklr.com/help/articles/platform-modules/the-sprinklr-apis/633c5c2359534970b26f96ae/
- Brand24 FAQ and MCP note: https://brand24.com/what-is-brand24/
