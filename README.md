# FoxBoo Signal

<p align="center">
  <img src="assets/foxboo-signal-hero.png" alt="FoxBoo Signal detecting viral signals across Instagram, TikTok, YouTube, and Facebook" width="720">
</p>

FoxBoo Signal is a local-first research and creative intelligence pipeline for
finding useful social, market, review, and competitor signals without handing
the workflow to a hosted black box.

It helps you collect allowed source data, normalize it, extract evidence-backed
insights, track viral and pre-viral trends, trace likely origins, and turn the
result into reports, graphs, prompts, and a dashboard workspace. The same
processed data is exposed through a CLI and MCP server so local agents can work
from stored evidence instead of raw chat context.

## What It Does

- Imports CSV, JSON, Markdown, URL queues, and approved source snapshots.
- Pulls only from reviewed public or official API paths, with source collectors
  disabled by default until credentials and feature flags are configured.
- Extracts pains, desires, objections, claims, risks, topics, entities,
  creators, tags, sounds, URLs, locations, and relationship hints.
- Scores niche opportunities, viral signals, and pre-viral candidates with
  traceable components.
- Builds evidence tables, Markdown reports, NetworkX graphs, source snapshots,
  and media prompt packs.
- Provides a Typer CLI, FastMCP server, and Streamlit dashboard over the same
  local SQLite database.

This repo is implemented module by module. The current implementation covers
the non-LLM MVP path: local storage, manual imports, safe public-source
collection helpers, normalization, deterministic analytics, graph research,
viral feature extraction, trend scoring, origin tracing, propagation graphs,
Markdown reports, MCP tools, CLI commands, an optional dashboard entrypoint,
and media prompt packs.

## Current Scope

The runtime scope stays local-first and offline-friendly.

- Python package: `src/foxboo_signal`
- Distribution and CLI name: `foxboo-signal`
- Typer CLI with project, import, collect, analyze, report, and health commands
- FastMCP stdio server with tools from `contracts/mcp_tools.json`
- Typed settings and local runtime paths
- Structured JSON logging setup
- Fake, oMLX OpenAI-compatible, and oMLX Anthropic-compatible LLM providers
- JSON Schema validation and one-attempt JSON repair support
- SQLite storage with repositories and progress-aware jobs
- Manual CSV, JSON, Markdown, and URL-list imports
- Idempotent manual imports and URL queues with duplicate skip counts
- URL safety checks and public webpage/product-page collectors
- Job-backed official social collectors that stay disabled by default and only
  run when approved credentials, feature flags, and source access exist
- Deterministic insight extraction, local embedding cache, topic clustering,
  NetworkX graph summaries, scoring, and Markdown reports
- M15 viral intelligence: first-class tags, creators, sounds, locations, URLs,
  trend candidates, time-window observations, origins, propagation graph,
  viral/pre-viral scores, watchlists, source snapshots, provider adapters,
  local schedules, and viral radar reports
- Streamlit dashboard module installed by the bootstrap script
- Optional media prompt pack generator with no ComfyUI requirement
- Conservative dependency groups in `pyproject.toml`
- Root `.env.example` and social source config examples
- Import, CLI, config, MCP, collector-safety, and no-network tests

The LLM provider layer is ready, but the MVP workflow does not require an LLM.

## Setup

Run the bootstrap script from the repo root:

```bash
bash scripts/bootstrap_mac.sh
```

Then copy the environment template:

```bash
cp .env.example .env
```

Fill only the sources you plan to use. Do not commit `.env`.

You can also copy the TOML template to the local runtime home:

```bash
mkdir -p ~/.foxboo-signal
cp config/config.example.toml ~/.foxboo-signal/config.toml
```

## Runtime Smoke Commands

After bootstrap, these commands should pass:

```bash
.venv/bin/python -m pytest -q
.venv/bin/ruff check .
.venv/bin/python -m foxboo_signal --version
.venv/bin/python -m foxboo-signal --version
.venv/bin/foxboo-signal --version
.venv/bin/foxboo-signal version
.venv/bin/foxboo-signal health
```

`python -m foxboo_signal` is the normal Python module command. The
`python -m foxboo-signal` form is kept as a small compatibility shim because
the M00 acceptance notes use the distribution-style name.

Live oMLX checks are optional. They only run when this environment variable is
set:

```bash
FOXBOO_SIGNAL_RUN_LIVE_OMLX_TESTS=1 .venv/bin/python -m pytest -q
```

## MVP Workflow

Create a project, import local data, analyze it, and render a Markdown report:

```bash
foxboo-signal project create "Portable espresso" --category "coffee gear" --country US --json
foxboo-signal import csv PROJECT_ID tests/fixtures/sample_reviews.csv --source sample_reviews
foxboo-signal analyze PROJECT_ID --graph-out exports/graph.gexf
foxboo-signal report niche PROJECT_ID --out exports/niche.md
```

Run viral intelligence after imports or approved source pulls:

```bash
foxboo-signal viral watchlist create PROJECT_ID "Priority tags" --type hashtag --value PocketEspresso
foxboo-signal viral provider list --json
foxboo-signal viral schedule create PROJECT_ID daily --interval-seconds 86400 --graph-type none --json
foxboo-signal viral features PROJECT_ID --json
foxboo-signal viral run PROJECT_ID --graph-out exports/viral.gexf --json
foxboo-signal viral trends PROJECT_ID --bucket day --json
foxboo-signal viral origins PROJECT_ID --json
foxboo-signal viral graph PROJECT_ID --graph-out exports/viral-propagation.gexf --json
foxboo-signal viral score PROJECT_ID --json
foxboo-signal viral report PROJECT_ID --json
```

The viral pipeline is non-LLM by default. It extracts tags, locations, creators,
sounds, URLs, and native relation hints, then computes velocity, acceleration,
growth, spread, novelty, origin confidence, and viral/pre-viral scores.
Origin means earliest known evidence in the local dataset unless native
relations prove more. Watchlists boost tracked hashtags, creators, sounds,
locations, URLs, and keywords without hiding untracked discoveries. Provider
pulls and social pulls write source snapshots with item counts, windows, and
resume cursors. Dashboard and MCP snapshot views show cursor fingerprints, not
raw provider cursors. Source and provider pull outputs also return cursor
presence and fingerprints instead of raw cursor strings. Paid provider adapters
use explicit endpoint templates and
mapped placeholders, so Sprinklr and Brand24 stay blocked until the tenant API
contract path is configured.

The same core path is exposed through MCP:

```bash
bash scripts/run_mcp_stdio.sh
```

MCP tools validate relative paths, public HTTPS URLs, DNS safety, payload size
intent, and source boundaries. They do not accept raw secret values.

Start the local dashboard with:

```bash
bash scripts/run_dashboard.sh
```

The dashboard reads the processed local database. It shows the signal workspace
after data has been imported and analyzed: overview metrics, source connection
status, source pull controls, paid provider readiness, watchlists, source
snapshots, local schedules, evidence links, content rows, insights, topic
keywords, viral radar, origin trail, score components, reports, jobs, and graph
tables. The connection form can save approved API credentials to local `.env`
with password-style fields. Paid provider forms can save allowlisted local
endpoint and credential settings, but MCP and pull inputs still never accept raw
tokens. The dashboard does not accept social-network passwords, cookies,
browser sessions, CAPTCHA tools, private profile URLs, or MCP-supplied raw
secrets.

Useful source commands:

```bash
foxboo-signal sources status --json
foxboo-signal sources test instagram --json
foxboo-signal collect source x --project-id PROJECT_ID --query "coffee" --max-results 25 --json
```

## Dependency Groups

Base install stays small enough for the MVP, but it includes the MCP SDK and
NetworkX because both are part of the non-LLM workflow. Heavier source-specific
packages stay optional:

```bash
.venv/bin/python -m pip install -e ".[dev,dashboard]"
pip install -e ".[config]"
pip install -e ".[storage]"
pip install -e ".[collectors]"
pip install -e ".[analytics]"
pip install -e ".[mcp]"
pip install -e ".[dashboard]"
pip install -e ".[media]"
```

The optional `x` group installs Tweepy for approved X API work:

```bash
pip install -e ".[x]"
```

X API access can be paid or restricted, so manual import remains the fallback.
The `collectors` group includes the official Meta SDK (`facebook-business`) for
Instagram and Facebook Graph API work. It also includes `playwright` and
`scrapy` for public webpage/product-page collection only, not social-network
scraping.

## Social Source Readiness

Source settings live in two places:

- `.env.example` for runtime toggles and credentials
- `config/social_sources.example.toml` for platform parameters, safe defaults,
  package groups, Python import names, MCP tool names, and Python library
  choices
- `docs/20_social_library_matrix.md` for Context7/PyPI-checked library
  versions, imports, and patch points
- `docs/21_social_self_setup.md` for the per-platform self-setup checklist

The selected public-source libraries are:

| Source | Access stance | Python library |
|---|---|---|
| Instagram | Approved Instagram Graph API only | `facebook-business` |
| TikTok | Manual snapshots first, Research API only when approved | `httpx` |
| Facebook | Approved Graph API or Page access now; Meta Content Library guarded | `facebook-business` |
| Twitter/X | Official API only when approved | `tweepy` |
| YouTube | Official Data API only | `google-api-python-client` |
| Reddit | Official API, read-only first | `praw` |
| Google Trends | `pytrends` or manual CSV export | `pytrends` |

The machine-readable priority order is Instagram, TikTok, Facebook, Twitter/X,
then YouTube, Reddit, and Google Trends as support sources.

Manual imports, URL-list import, webpage collection, product-page collection,
MCP tool exposure, redacted connection status, and job-backed social source
pulls are implemented. Official social APIs are still disabled by default. A
collector only runs when local `.env` has the required approved credentials and
the exact live feature flag for that collector is enabled. Missing setup returns
a job-backed warning without making a network call. CLI, dashboard, and MCP
source pulls reject secret-shaped query and cursor values before network access.
Meta Content Library is registered as an MCP tool, but it is intentionally
guarded until the approved endpoint adapter is implemented.

When a social source or provider adapter changes, patch the runtime adapter,
tests, `.env.example`, `config/social_sources.example.toml`, `pyproject.toml`,
`contracts/mcp_tools.json`, `docs/19_social_source_readiness.md`, and
`docs/21_social_self_setup.md` together. That keeps credentials, endpoint
templates, libraries, source parameters, and MCP contracts from drifting.

## MCP And UI Direction

MCP should sit on top of ingested and processed data. The intended flow is:

```text
import or collect allowed signals
  -> normalize and dedupe
  -> extract insights, topics, viral features, graph, scores, and reports
  -> expose the processed workspace through MCP, CLI, and UI
```

The product direction is in `docs/22_mcp_ui_signal_workspace_plan.md`. The
source connection and pull tracker is in
`docs/23_source_connections_pull_tracking.md`. The M15 viral intelligence
design is in `docs/24_viral_intelligence_pipeline.md`.

## Safety Rules

- Do not store secrets in this repo.
- Do not use login cookies, browser profiles, CAPTCHA solvers, or private URLs.
- Prefer official APIs.
- Use manual imports when an API is unavailable, paid, restricted, or unstable.
- Keep tests offline. No test should call a live network service.

## Project Map

```text
START_HERE_FOR_CODEX.md           Main handoff prompt
modules/                          Module-by-module implementation specs
docs/                             Product and architecture notes
contracts/                        JSON and MCP contracts
schemas/                          Data model drafts
config/                           Config and runtime examples
scripts/                          Bootstrap and smoke helpers
src/foxboo_signal/                Python package
tests/                            Runtime tests for implemented modules
```
