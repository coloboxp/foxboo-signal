# Analytics and Scoring Specification

## Extraction dimensions

FoxBoo Signal extracts the following dimensions from source text.

### Pain point

A repeated problem, frustration, failure, or annoyance.

### Desire

A wanted outcome, emotional state, convenience, status, saving, or transformation.

### Objection

A reason someone may not buy, trust, or use the product/category.

### Praise

Positive user feedback.

### Missing feature

Something users explicitly wish existed.

### Purchase trigger

Event or condition that makes a buyer likely to act.

### Competitor claim

A promise made by a competitor or current market offer.

### Hook pattern

A repeated opener, format, or creative pattern.

### Risk

Legal, safety, brand, policy, or claim risk.

## Sentiment

MVP can use a hybrid approach:

- deterministic lexicon baseline for tests,
- LLM classification for richer labels,
- optional VADER for social text.

Recommended sentiment labels:

```text
very_negative
negative
mixed
neutral
positive
very_positive
```

## Opportunity score

Default formula:

```text
opportunity_score =
  0.25 * trend_growth
+ 0.20 * engagement_velocity
+ 0.20 * pain_intensity
+ 0.15 * competitor_gap
+ 0.10 * audience_fit
+ 0.10 * creative_feasibility
- 0.20 * risk_score
```

All components are normalized to 0..100 except risk penalty.

## Component definitions

### trend_growth

Evidence that interest is growing over time.

Inputs:

- Google Trends change,
- increase in source mentions,
- recency-weighted topic growth,
- TikTok/YouTube/Reddit fresh activity when available.

### engagement_velocity

How fast attention accumulates.

Inputs:

- views per day,
- comments per day,
- upvotes per day,
- engagement relative to account/channel baseline when known.

### pain_intensity

How strong and repeated buyer pain is.

Inputs:

- negative sentiment ratio,
- frequency of complaint cluster,
- emotional language strength,
- refund/return/failure mentions.

### competitor_gap

How weak current solutions appear.

Inputs:

- complaints about competitor products,
- unsupported claims,
- lack of content around a pain point,
- underused creative angle.

### audience_fit

How well the opportunity fits the configured target buyer.

Inputs:

- extracted persona fit,
- source/platform fit,
- demographic/context clues,
- user-provided brand rules.

### creative_feasibility

How cheaply and believably the team can create content around it.

Inputs:

- visual demonstrability,
- simple before/after,
- UGC suitability,
- product proof availability.

### risk_score

Penalty for legal, policy, or brand risk.

Inputs:

- health/financial/legal/safety claims,
- unverified performance claims,
- sensitive audiences,
- platform policy risk,
- privacy risk.

## Insight score

For each insight:

```text
insight_score =
  0.35 * frequency
+ 0.25 * intensity
+ 0.20 * recency
+ 0.10 * source_diversity
+ 0.10 * actionability
```

## Topic score

```text
topic_score =
  0.30 * item_count_normalized
+ 0.25 * engagement_normalized
+ 0.20 * recency
+ 0.15 * sentiment_extremity
+ 0.10 * source_diversity
```

## Graph scores

### Central creators/topics

Use degree centrality and weighted degree.

### Bridge creators/topics

Use betweenness centrality.

### Community detection

Use a stable community detection method supported by NetworkX. Keep output explainable.

## Viral Intelligence Scores

M15 adds two non-LLM trend scores.

### normalized engagement

```text
engagement =
  views * 0.15
+ likes * 1
+ comments * 4
+ shares * 6
+ reposts * 6
+ saves * 5
+ upvotes * 1
```

### viral score

```text
viral_score =
  0.25 * engagement_velocity
+ 0.20 * mention_velocity
+ 0.15 * acceleration
+ 0.15 * spread
+ 0.10 * graph_centrality
+ 0.10 * sustainedness
+ 0.05 * confidence
+ watchlist_boost
- risk_penalty
```

Use this for topics that already have visible attention.

### pre-viral score

```text
pre_viral_score =
  0.25 * growth
+ 0.20 * acceleration
+ 0.15 * novelty
+ 0.15 * source_spread
+ 0.10 * creator_spread
+ 0.10 * bridge_amplification
+ 0.05 * geo_spread
+ watchlist_boost
- risk_penalty
```

Use this for early signals. A small trend with fast growth can rank above an old
high-volume trend if the old trend is flat.

`watchlist_boost` is capped at `0.20`. It helps tracked hashtags, creators,
sounds, URLs, locations, and keywords surface faster, but the pipeline still
keeps untracked candidates visible.

### origin confidence

Origin confidence uses timestamp quality, evidence count, origin rank, and
native relation hints. Labels must stay honest:

```text
earliest_observed
probable_origin
proven_relation_origin
```

Do not say "true origin" unless the collected data proves it.

## Report caveats

Reports must include a caveats section when:

- source coverage is thin,
- only one source type was used,
- trend data is missing,
- source API failed,
- data is manually imported and may be biased,
- local model output failed validation.
