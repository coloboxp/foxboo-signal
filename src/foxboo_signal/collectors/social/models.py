"""Typed models for approved social source pulls."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class SocialPullRequest(BaseModel):
    """A bounded, project-scoped source pull request."""

    project_id: str
    source: str
    query: str | None = None
    max_results: int = Field(default=25, ge=1, le=100)
    since: str | None = None
    until: str | None = None
    cursor: str | None = None
    source_params: dict[str, Any] = Field(default_factory=dict)


class SocialItem(BaseModel):
    """Normalized item returned by a source client before storage."""

    platform: str
    external_id: str | None = None
    url: str | None = None
    title: str | None = None
    text: str
    content_type: str = "social_post"
    published_at: str | None = None
    author: str | None = None
    engagement: dict[str, Any] = Field(default_factory=dict)
    raw: dict[str, Any] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)


class SocialFetchResult(BaseModel):
    """Client fetch result before repository persistence."""

    items: list[SocialItem] = Field(default_factory=list)
    next_cursor: str | None = None
    warnings: list[str] = Field(default_factory=list)


class SocialPullResult(BaseModel):
    """Stored source pull result with job and cursor metadata."""

    job_id: str
    project_id: str
    source: str
    fetched: int = 0
    raw_items_created: int = 0
    content_items_created: int = 0
    skipped_existing: int = 0
    next_cursor: str | None = None
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
