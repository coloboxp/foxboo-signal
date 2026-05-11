# Product Definition

## Product name

FoxBoo Signal

## Product category

Local-first AI market research, social listening, review mining, and creative intelligence platform.

## Product thesis

Most marketing content tools start from a prompt and guess. FoxBoo Signal starts from evidence: public reviews, social posts, creator activity, trend signals, competitor pages, and product data. It turns these signals into ranked opportunities, reports, hooks, scripts, and media prompts.

## Inspired by

Higgsfield's Marketing Studio and Skills/MCP workflow shape:

- product URL to creative asset,
- avatars/personas,
- UGC/professional ad modes,
- multi-step creative workflows,
- agent-accessible generation tools,
- reusable history and assets.

FoxBoo Signal does not attempt to clone Higgsfield's full video quality, model catalog, or polished UI in MVP. It copies the more valuable internal pattern: research -> insight -> strategy -> creative brief.

## Target users

### Growth lead

Needs to identify promising niches, weak competitors, trending hooks, and campaign tests quickly.

### Marketing strategist

Needs evidence-backed reports, competitor teardowns, and weekly market radar.

### Creative lead

Needs hooks, scripts, shot lists, storyboard prompts, UGC briefs, and ad angles based on real buyer pains.

### Founder/operator

Needs a cheap local system to research products and ad angles without expensive SaaS tools.

### Analyst/researcher

Needs social network graphs, topic clusters, source evidence, and repeatable workflows.

## Core jobs to be done

1. Given a product/category, find rising niches and rank them.
2. Given a product URL, mine buyer pains, desires, objections, and missing features.
3. Given competitors, identify their claims, repeated hooks, weak angles, and gaps.
4. Given a social niche, map creators, hashtags, communities, and formats.
5. Given source evidence, create hooks, scripts, and creative briefs.
6. Given a watchlist, produce a weekly trend and competitor radar.

## Inputs

- Product URL.
- Product title/description/images.
- Competitor URLs.
- Category keyword.
- YouTube search query/channel/video URL.
- Reddit query/subreddit/thread URL.
- Google Trends keyword export or query.
- TikTok Creative Center manually collected snapshots.
- CSV/JSON/Markdown manual imports.
- Internal brand rules and claim rules.

## Outputs

- Niche opportunity report.
- Review mining report.
- Competitor teardown.
- Social network map.
- Weekly growth radar.
- Hook bank.
- UGC script pack.
- Storyboard and shot list.
- Image/video prompt pack.
- Evidence table.
- Risk and proof-needed table.

## Product principles

### Evidence first

Every generated insight must point to source items.

### Local first

Default inference runs locally through oMLX on Mac. External LLM calls are optional, not required.

### Free first

Use free/open tools and official APIs where possible. Paid SaaS connectors are optional modules, not MVP dependencies.

### Modular

Everything is a module: collectors, analytics, graphing, reports, creative generation, MCP, dashboard.

### Agent-friendly

Expose tools through MCP and CLI. Use strict JSON contracts. Agents should not parse vague prose when structured data is available.

### Safe by design

No private data scraping, no access-control bypass, no sensitive personal tracking, no unproven ad claims.

## Product boundaries

### In scope

- Public data collection within allowed rules.
- Manual import of data from platforms with limited APIs.
- Review mining.
- Social listening.
- Topic clustering.
- Sentiment and complaint extraction.
- Network graph analysis.
- Opportunity scoring.
- Report and creative brief generation.
- MCP interface for Claude Desktop/Claude Code.
- CLI interface.
- Local Mac/oMLX runtime.

### Out of scope for MVP

- Production-grade video generation studio.
- Fully automated posting to social networks.
- Paid ad buying.
- Automated scraping behind login walls.
- Identifying or tracking private individuals.
- Cold outreach automation.
- Claim generation without proof tracking.
