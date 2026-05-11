"""Typed storage models used by repositories and services."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class Project(BaseModel):
    id: str
    name: str
    category: str | None = None
    country: str | None = None
    target_audience: str | None = None
    brand_rules: dict[str, Any] = Field(default_factory=dict)
    claim_rules: dict[str, Any] = Field(default_factory=dict)
    scoring_weights: dict[str, Any] = Field(default_factory=dict)
    created_at: str
    updated_at: str


class Source(BaseModel):
    id: str
    project_id: str
    name: str
    type: str
    base_url: str | None = None
    auth_mode: str = "none"
    enabled: bool = True
    rate_limit: dict[str, Any] = Field(default_factory=dict)
    compliance_notes: str | None = None
    created_at: str


class Watchlist(BaseModel):
    id: str
    project_id: str
    name: str
    watchlist_type: str
    values: list[str] = Field(default_factory=list)
    active: bool = True
    created_at: str
    updated_at: str


class SourceSnapshot(BaseModel):
    id: str
    project_id: str
    source_id: str | None = None
    source_name: str | None = None
    platform: str | None = None
    snapshot_type: str
    window_start: str | None = None
    window_end: str | None = None
    item_count: int = 0
    cursor: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: str


class RawItem(BaseModel):
    id: str
    project_id: str
    source_id: str | None = None
    external_id: str | None = None
    url: str | None = None
    raw_text: str | None = None
    raw_json: dict[str, Any] = Field(default_factory=dict)
    raw_html_path: str | None = None
    fetched_at: str
    status: str = "ok"
    error_message: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ContentItem(BaseModel):
    id: str
    project_id: str
    source_id: str | None = None
    raw_item_id: str | None = None
    url: str | None = None
    canonical_url: str | None = None
    title: str | None = None
    body_text: str
    platform: str | None = None
    content_type: str | None = None
    language: str | None = None
    country: str | None = None
    published_at: str | None = None
    collected_at: str
    author_hash: str | None = None
    author_public_label: str | None = None
    engagement: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)
    duplicate_group_id: str | None = None
    text_hash: str | None = None


class Embedding(BaseModel):
    id: str
    project_id: str
    content_item_id: str
    provider_name: str
    model_name: str
    dimension: int
    vector: list[float] = Field(default_factory=list)
    text_hash: str | None = None
    created_at: str


class Insight(BaseModel):
    id: str
    project_id: str
    insight_type: str
    text: str
    summary: str | None = None
    sentiment: str | None = None
    confidence: float = 0
    score: float = 0
    claim_risk: str = "unknown"
    proof_needed: str | None = None
    evidence_item_ids: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: str


class Topic(BaseModel):
    id: str
    project_id: str
    label: str
    summary: str | None = None
    keywords: list[str] = Field(default_factory=list)
    item_ids: list[str] = Field(default_factory=list)
    sentiment: dict[str, Any] = Field(default_factory=dict)
    source_distribution: dict[str, Any] = Field(default_factory=dict)
    created_at: str


class ContentItemFeature(BaseModel):
    id: str
    project_id: str
    content_item_id: str
    platform: str | None = None
    external_id: str | None = None
    creator_hash: str | None = None
    creator_label: str | None = None
    language: str | None = None
    country: str | None = None
    location_name: str | None = None
    location_country: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    sound_id: str | None = None
    sound_name: str | None = None
    media_type: str | None = None
    format: str | None = None
    duration_seconds: float | None = None
    engagement_score: float = 0
    published_at: str | None = None
    collected_at: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: str


class ContentItemEntity(BaseModel):
    id: str
    project_id: str
    content_item_id: str
    entity_type: str
    value: str
    normalized_value: str
    source: str = "deterministic"
    confidence: float = 1
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: str


class TrendCandidate(BaseModel):
    id: str
    project_id: str
    candidate_type: str
    label: str
    normalized_label: str
    evidence_item_ids: list[str] = Field(default_factory=list)
    entity_ids: list[str] = Field(default_factory=list)
    status: str = "active"
    first_seen: str | None = None
    last_seen: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: str
    updated_at: str


class TrendObservation(BaseModel):
    id: str
    project_id: str
    candidate_id: str
    window_start: str
    window_end: str
    bucket: str
    mention_count: int = 0
    unique_creators: int = 0
    total_engagement: float = 0
    mention_velocity: float = 0
    engagement_velocity: float = 0
    acceleration: float = 0
    growth_score: float = 0
    source_spread: float = 0
    creator_spread: float = 0
    geo_spread: float = 0
    novelty_score: float = 0
    confidence: float = 0
    components: dict[str, Any] = Field(default_factory=dict)
    created_at: str


class OriginCandidate(BaseModel):
    id: str
    project_id: str
    candidate_id: str
    content_item_id: str
    origin_type: str
    origin_rank: int = 1
    confidence: float = 0
    reason: str
    first_seen_at: str | None = None
    published_at: str | None = None
    evidence: dict[str, Any] = Field(default_factory=dict)
    created_at: str


class ViralSchedule(BaseModel):
    id: str
    project_id: str
    name: str
    bucket: str = "day"
    interval_seconds: int = 86400
    graph_type: str = "gexf"
    active: bool = True
    next_run_at: str | None = None
    last_run_at: str | None = None
    last_job_id: str | None = None
    iterations_run: int = 0
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: str
    updated_at: str


class Score(BaseModel):
    id: str
    project_id: str
    target_type: str
    target_id: str
    score_name: str
    score_value: float
    components: dict[str, Any] = Field(default_factory=dict)
    explanation: str | None = None
    created_at: str


class Report(BaseModel):
    id: str
    project_id: str
    report_type: str
    title: str
    markdown: str
    json_payload: dict[str, Any] = Field(default_factory=dict)
    created_at: str


class Job(BaseModel):
    id: str
    project_id: str | None = None
    job_type: str
    status: str
    progress_current: int = 0
    progress_total: int = 0
    eta_seconds: float | None = None
    message: str | None = None
    resumable: bool = True
    input: dict[str, Any] = Field(default_factory=dict)
    output: dict[str, Any] = Field(default_factory=dict)
    error_message: str | None = None
    created_at: str
    started_at: str | None = None
    finished_at: str | None = None
