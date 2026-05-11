# Data Model

## Design principles

- Store raw source data separately from normalized content.
- Keep every generated insight traceable to evidence IDs.
- Avoid storing personal data unless necessary for public creator analysis.
- Hash author identifiers by default.
- Store source failures as first-class records.
- Do not assume all sources have the same engagement fields.
- Keep batch imports idempotent. A project cannot have two sources with the
  same name, and a source cannot store the same raw external ID or raw URL
  twice. Normalized content can still share a canonical URL so the dedupe stage
  can group cross-source evidence instead of hiding it.

## Core entities

### Project

A research workspace.

Fields:

```text
id
name
category
country
target_audience
brand_rules_json
claim_rules_json
scoring_weights_json
created_at
updated_at
```

### Source

A configured source type.

```text
id
project_id
name
type
base_url
auth_mode
enabled
rate_limit_json
compliance_notes
created_at
```

### Raw item

Raw imported/fetched data.

```text
id
project_id
source_id
external_id
url
raw_text
raw_json
raw_html_path
fetched_at
status
error_message
metadata_json
```

### Content item

Normalized analysis-ready item.

```text
id
project_id
source_id
raw_item_id
url
canonical_url
title
body_text
platform
content_type
language
country
published_at
collected_at
author_hash
author_public_label
engagement_json
metadata_json
duplicate_group_id
text_hash
```

### Insight

Extracted structured insight.

```text
id
project_id
insight_type
text
summary
sentiment
confidence
score
claim_risk
proof_needed
evidence_item_ids_json
metadata_json
created_at
```

Insight types:

```text
pain_point
desire
objection
praise
missing_feature
purchase_trigger
competitor_claim
hook_pattern
trend
risk
creative_angle
```

### Topic

Clustered theme.

```text
id
project_id
label
summary
keywords_json
item_ids_json
sentiment_json
source_distribution_json
created_at
```

### Graph node

```text
id
project_id
node_type
label
normalized_label
metadata_json
```

Node types:

```text
creator
brand
product
topic
hashtag
claim
pain_point
source
format
sound
```

### Graph edge

```text
id
project_id
source_node_id
target_node_id
edge_type
weight
first_seen
last_seen
metadata_json
```

### Watchlist

Tracked tags, keywords, creators, locations, sounds, URLs, or competitors.
M15 uses active watchlists to boost matching trend candidates.

```text
id
project_id
name
watchlist_type
values_json
active
created_at
updated_at
```

### Source snapshot

One summary row for a social pull, provider pull, or manual snapshot import.
This keeps source windows, cursors, and item counts visible.

```text
id
project_id
source_id
source_name
platform
snapshot_type
window_start
window_end
item_count
cursor
metadata_json
created_at
```

## Viral Intelligence Entities

M15 adds first-class viral tables so tags, locations, creators, sounds, origins,
and time-series metrics are not hidden only inside `metadata_json`.

### Content item feature

One normalized feature row per content item.

```text
id
project_id
content_item_id
platform
external_id
creator_hash
creator_label
language
country
location_name
location_country
latitude
longitude
sound_id
sound_name
media_type
format
duration_seconds
engagement_score
published_at
collected_at
metadata_json
created_at
```

### Content item entity

Extracted tags, mentions, creators, URLs, domains, locations, sounds, phrases,
platforms, and content types.

```text
id
project_id
content_item_id
entity_type
value
normalized_value
source
confidence
metadata_json
created_at
```

### Item relation

Native relation hints such as reply, quote, repost, duet, stitch, or parent.

```text
id
project_id
source_content_item_id
target_content_item_id
relation_type
source_external_id
target_external_id
platform
confidence
observed_at
metadata_json
created_at
```

### Trend candidate

One grouped trend candidate, usually based on a tag, phrase, sound, URL,
domain, creator, location, or country.

```text
id
project_id
candidate_type
label
normalized_label
evidence_item_ids_json
entity_ids_json
status
first_seen
last_seen
metadata_json
created_at
updated_at
```

### Trend observation

One time-window metric row per trend candidate.

```text
id
project_id
candidate_id
window_start
window_end
bucket
mention_count
unique_creators
total_engagement
mention_velocity
engagement_velocity
acceleration
growth_score
source_spread
creator_spread
geo_spread
novelty_score
confidence
components_json
created_at
```

### Origin candidate

Origin tracing is evidence-backed and confidence-scored. It should not claim a
global true origin unless the data proves it.

```text
id
project_id
candidate_id
content_item_id
origin_type
origin_rank
confidence
reason
first_seen_at
published_at
evidence_json
created_at
```

### Pipeline checkpoint

Long viral jobs store resumable stage status.

```text
id
project_id
pipeline_name
stage
status
last_cursor
processed_count
total_count
metadata_json
updated_at
```

### Viral schedule

Local schedule rows for repeated viral scans. A cron job, launchd job, MCP
client, or dashboard action can run due schedules once.

```text
id
project_id
name
bucket
interval_seconds
graph_type
active
next_run_at
last_run_at
last_job_id
iterations_run
metadata_json
created_at
updated_at
```

### Score

```text
id
project_id
target_type
target_id
score_name
score_value
components_json
explanation
created_at
```

### Report

```text
id
project_id
report_type
title
markdown
json_payload
created_at
```

### Job

```text
id
project_id
job_type
status
input_json
output_json
error_message
created_at
started_at
finished_at
```

## Data retention

MVP default:

- Keep raw data locally until user deletes project.
- Keep evidence links and source IDs.
- Hash author names by default.
- Provide deletion by project.

## SQL

See `schemas/schema.sql`.
