# Prompt Catalog

These are reusable workflows exposed through MCP prompts and stored under `prompts/workflows/`.

## Prompt: niche_opportunity_scan

### Purpose

Find promising sub-niches and creative opportunities in a category.

### Arguments

```text
category
country
time_window
target_audience
competitors optional
sources optional
```

### Required behavior

- Collect/import available sources.
- Extract pains, desires, objections, trends, claims.
- Rank opportunities.
- Produce report and hook bank.
- Include caveats for missing sources.

### Output structure

```text
1. Executive summary
2. Source coverage
3. Top opportunities
4. Buyer pains/desires
5. Competitor gaps
6. Social/trend signals
7. Recommended experiments
8. Hooks/scripts
9. Evidence table
10. Caveats
```

## Prompt: review_counter_narrative

### Purpose

Mine reviews and competitor claims to find alternative ad angles that buyers may believe more.

### Arguments

```text
product_url
competitor_urls
review_sources
brand_rules
claim_rules
```

### Output structure

```text
1. Repeated complaints
2. Repeated praise
3. Missing features
4. Objections
5. Competitor claims buyers doubt
6. Counter-narrative angles
7. Proof needed
8. UGC hooks
9. Scripts
10. Evidence table
```

## Prompt: competitor_ad_teardown

### Purpose

Analyze competitor content/ad snapshots.

### Arguments

```text
competitor_name
competitor_urls
platform
window
```

### Output structure

```text
1. Competitor positioning
2. Repeated hooks
3. Claims
4. Formats
5. Audience assumptions
6. Weak spots
7. Counter-angles
8. Risk flags
```

## Prompt: creator_network_map

### Purpose

Map creators, hashtags, topics, and bridge nodes in a niche.

### Arguments

```text
niche
platform
region
seed_creators optional
seed_hashtags optional
```

### Output structure

```text
1. Network summary
2. Top creators/nodes
3. Bridge creators/topics
4. Communities
5. Hashtag clusters
6. Outreach/research candidates
7. Caveats
```

## Prompt: weekly_growth_radar

### Purpose

Produce a weekly radar of rising/falling trends, new competitor moves, and content tests.

### Arguments

```text
project_id
week_start
watchlist_keywords
watchlist_competitors
```

### Output structure

```text
1. This week's changes
2. Rising signals
3. Falling signals
4. New complaints
5. Competitor moves
6. Recommended tests
7. Risks and caveats
```

## Prompt: creative_brief_from_insights

### Purpose

Turn selected evidence-backed insights into creative assets.

### Arguments

```text
project_id
insight_ids
ad_format
brand_rules
claim_rules
```

### Output structure

```text
1. Strategy
2. Target buyer
3. Core pain/desire
4. Hook bank
5. Scripts
6. Storyboard
7. Shot list
8. Media prompts
9. Claims to avoid
10. Proof checklist
```
