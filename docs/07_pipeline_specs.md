# Pipeline Specifications

## Common pipeline rules

Every pipeline must:

- create or use an existing project,
- record source coverage,
- save raw inputs,
- normalize/dedupe before analytics,
- return evidence-backed outputs,
- report failed or skipped sources,
- never silently invent source facts.

## Pipeline 1: Niche opportunity scan

### Input

```text
category keyword
country/region
time window
target audience
competitor URLs/names optional
source list optional
```

### Steps

```text
1. Create project or load existing project.
2. Collect/import source data:
   - YouTube videos/comments if configured.
   - Reddit posts/comments if configured.
   - Google Trends data or manual trends import.
   - TikTok Creative Center snapshots if available.
   - product/competitor pages if provided.
3. Normalize and dedupe.
4. Extract pains, desires, objections, claims, trends.
5. Cluster topics.
6. Build brand/topic/creator/hashtag graph where data exists.
7. Score opportunities.
8. Generate report and creative outputs.
```

### Output

- top sub-niches,
- rising keywords/topics,
- strongest complaints,
- competitor gaps,
- opportunity score table,
- recommended tests,
- hook bank,
- evidence table.

## Pipeline 2: Review counter-narrative

### Input

```text
product URL
competitor URLs
review files/URLs
brand rules
claim rules
```

### Steps

```text
1. Collect product details.
2. Import/scrape reviews where allowed.
3. Normalize reviews.
4. Extract repeated complaints, objections, praise, missing features.
5. Extract competitor claims.
6. Identify believable counter-narratives.
7. Flag proof needed.
8. Generate hooks and scripts.
```

### Output

- repeated complaint clusters,
- emotional drivers,
- competitor promises buyers doubt,
- counter-narrative angles,
- proof needed,
- UGC scripts.

## Pipeline 3: Competitor ad teardown

### Input

```text
competitor name
competitor URLs
social/ad snapshots
platform
window
```

### Steps

```text
1. Collect/import competitor assets.
2. Extract hooks, claims, formats, CTAs.
3. Cluster repeated angles.
4. Score saturation and gap.
5. Generate teardown report.
```

### Output

- repeated hooks,
- claims and risk,
- content formats,
- missing angles,
- counter-positioning,
- test ideas.

## Pipeline 4: Creator network map

### Input

```text
niche keyword
platform
region
seed creators/hashtags optional
```

### Steps

```text
1. Collect/import creator/video/post data.
2. Extract creators, hashtags, topics, sounds, formats.
3. Build graph.
4. Compute centrality and communities.
5. Identify bridge creators and underused clusters.
6. Export graph and report.
```

### Output

- top creators,
- bridge creators,
- hashtag/topic clusters,
- community summaries,
- possible collaboration targets,
- caveats.

## Pipeline 5: Weekly growth radar

### Input

```text
project
watchlist competitors
watchlist keywords
date range
```

### Steps

```text
1. Collect new source items.
2. Compare topics/scores to previous period.
3. Detect new pains, claims, formats, and competitor moves.
4. Generate weekly report.
```

### Output

- what is rising,
- what is fading,
- new competitor signals,
- new buyer complaints,
- recommended experiments,
- risk alerts.

## Pipeline 6: Viral intelligence radar

### Input

```text
project
watchlist keywords/hashtags/creators/sounds/locations optional
approved social sources or manual snapshots
time bucket: 15m, hour, or day
graph export path optional
```

### Steps

```text
1. Import or pull allowed source items.
2. Normalize and dedupe content.
3. Extract first-class features: tags, creators, locations, sounds, URLs,
   engagement, and relation hints.
4. Generate trend candidates from tags, sounds, URLs, domains, creators,
   locations, countries, and repeated phrases. Active watchlists boost matching
   candidates but do not hide untracked candidates.
5. Compute time-window metrics: mentions, creators, engagement, velocity,
   acceleration, growth, spread, novelty, and confidence.
6. Trace origins as earliest observed evidence or relation-backed origins.
7. Build directed propagation graph.
8. Score viral and pre-viral candidates.
9. Generate viral radar report and expose results through CLI, MCP, and UI.
10. Write source snapshots for social pulls, paid provider pulls, and manual
    TikTok snapshots so repeated scans can be audited.
```

### Output

- ranked viral trends,
- ranked pre-viral trends,
- trend metrics per time window,
- origin candidates with confidence and caveats,
- propagation graph,
- tags, locations, creators, sounds, and evidence item IDs,
- viral radar report.

## Pipeline 7: Creative brief from insights

### Input

```text
project
selected insight IDs
brand rules
ad format
```

### Steps

```text
1. Load insights and evidence.
2. Generate creative angles.
3. Generate hooks.
4. Generate scripts.
5. Generate storyboard and shot list.
6. Generate media prompts.
7. Attach claim guardrails.
```

### Output

- creative brief,
- hooks,
- scripts,
- shot list,
- prompts,
- proof-needed checklist.
