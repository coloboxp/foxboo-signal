# Free and Open Alternatives Research

## Purpose

FoxBoo Signal should use free/open components where practical. There is no single free Higgsfield clone. The useful stack is a combination of collectors, analytics, MCP, dashboards, and optional media tools.

## Data collection

| Tool/source | Use | MVP stance |
|---|---|---|
| YouTube Data API | Videos, channels, comments, search | Use official API with key |
| Reddit API | Posts/comments/subreddits | Use official API with credentials |
| Google Trends | Search interest and rising queries | Use pytrends/manual export with caveats |
| TikTok Creative Center | Trends, top ads, hashtags, creators, videos | Manual snapshot/import first |
| Scrapy | Structured crawling | Use for allowed public pages only |
| Playwright | JS-heavy public pages | Use carefully for public pages only, no bypassing protections |
| Crawlee | Robust crawling | Optional public-page idea only, no proxies or bypass behavior |
| Firecrawl | LLM-ready markdown crawling | Optional public-page idea only, no social scraping |

## Analytics

| Tool | Use | MVP stance |
|---|---|---|
| deterministic hash embeddings | Embeddings | Default non-LLM MVP baseline, no model download |
| sentence-transformers | Embeddings | Optional integration path after the hash baseline |
| BERTopic | Topic clustering | Optional after baseline clustering |
| VADER | Social sentiment baseline | Optional baseline |
| NetworkX | Graph analysis | Use |
| Gephi | Graph visualization | Export support optional |
| DuckDB | Local analytics | Use |

## Dashboards

| Tool | Use | MVP stance |
|---|---|---|
| Streamlit | Fast local dashboard | Use first |
| Metabase | BI dashboards | Later |
| Superset | Advanced BI | Later |

## Media generation

| Tool | Use | MVP stance |
|---|---|---|
| ComfyUI | Node-based image/video workflows | Optional module |
| Stable Diffusion WebUI | Image generation | Optional |
| Open-Sora / Wan-style models | Video experiments | Later, not core |

## Social publishing

| Tool | Use | MVP stance |
|---|---|---|
| Postiz | Open-source social scheduling | Later |
| Mixpost | Social media management | Later |
| Socioboard | Social dashboard | Later |

## Decision

Build the analytics and report engine first. Media/publishing tools are downstream connectors.
