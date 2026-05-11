"""Models for paid provider search pulls."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ProviderPullRequest(BaseModel):
    """Bounded provider search request.

    Provider credentials and endpoint settings always come from local env, never MCP
    input. This keeps dashboard and MCP calls shareable without leaking secrets.
    """

    project_id: str
    provider: str
    query: str
    max_results: int = Field(default=25, ge=1, le=100)
    since: str | None = None
    until: str | None = None
    cursor: str | None = None
    provider_params: dict[str, Any] = Field(default_factory=dict)
