"""Generic REST adapters for paid social-listening providers.

The providers below expose different enterprise contracts, and some tenants use
environment-specific hosts. The adapter therefore keeps endpoint and auth knobs
in env while normalizing the common mention/search response shapes into
``SocialItem`` records for the rest of the pipeline.
"""

from __future__ import annotations

import base64
import binascii
import json
import socket
import string
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from ipaddress import ip_address
from typing import Any
from urllib.parse import parse_qs, urljoin, urlsplit

import httpx

from foxboo_signal.collectors.social.models import SocialFetchResult, SocialItem
from foxboo_signal.core.logging import redact_secrets

from .models import ProviderPullRequest

GENERIC_CONTRACT_PLACEHOLDER_ENDPOINTS = {"/search"}
PROVIDER_CURSOR_PREFIX = "foxboo-provider-cursor:v1:"
PROVIDER_CURSOR_FIELDS = {
    "brandwatch": {"cursor", "page", "query_id", "query_group_id"},
    "talkwalker": {"cursor", "offset", "next"},
    "meltwater": {"cursor", "page"},
}


@dataclass(frozen=True)
class ProviderSpec:
    """Local configuration contract for one paid listening provider."""

    provider_id: str
    display_name: str
    docs_url: str
    feature_key: str
    base_url_key: str
    token_key: str
    endpoint_key: str
    method_key: str
    default_base_url: str | None = None
    endpoint_template: str = ""
    default_method: str = "GET"
    token_placement: str = "bearer_header"
    requires_public_contract_endpoint: bool = False
    required_env_keys: tuple[str, ...] = ()
    optional_env_keys: tuple[str, ...] = ()
    path_params: dict[str, str] = field(default_factory=dict)
    notes: str = ""


PROVIDER_SPECS: dict[str, ProviderSpec] = {
    "brandwatch": ProviderSpec(
        provider_id="brandwatch",
        display_name="Brandwatch",
        docs_url="https://developers.brandwatch.com/docs/retrieving-mentions",
        feature_key="FOXBOO_SIGNAL_ENABLE_PROVIDER_BRANDWATCH",
        base_url_key="BRANDWATCH_API_BASE_URL",
        token_key="BRANDWATCH_ACCESS_TOKEN",
        endpoint_key="BRANDWATCH_SEARCH_ENDPOINT",
        method_key="BRANDWATCH_SEARCH_METHOD",
        default_base_url="https://api.brandwatch.com",
        endpoint_template="/projects/{project_id}/data/mentions",
        required_env_keys=("BRANDWATCH_PROJECT_ID",),
        optional_env_keys=(
            "BRANDWATCH_QUERY_ID",
            "BRANDWATCH_QUERY_GROUP_ID",
            "BRANDWATCH_DEFAULT_WINDOW_DAYS",
            "BRANDWATCH_DEFAULT_PAGE",
            "BRANDWATCH_ORDER_BY",
            "BRANDWATCH_ORDER_DIRECTION",
        ),
        path_params={"project_id": "BRANDWATCH_PROJECT_ID"},
        notes="Consumer Research Mentions endpoint. Requires project id and query id or query group id.",
    ),
    "talkwalker": ProviderSpec(
        provider_id="talkwalker",
        display_name="Talkwalker",
        docs_url="https://developer.talkwalker.com/api/search-api/retrieve-documents-from-global-index",
        feature_key="FOXBOO_SIGNAL_ENABLE_PROVIDER_TALKWALKER",
        base_url_key="TALKWALKER_API_BASE_URL",
        token_key="TALKWALKER_ACCESS_TOKEN",
        endpoint_key="TALKWALKER_SEARCH_ENDPOINT",
        method_key="TALKWALKER_SEARCH_METHOD",
        default_base_url="https://api.talkwalker.com",
        endpoint_template="/api/v1/search/results",
        token_placement="query_access_token",
        optional_env_keys=(
            "TALKWALKER_PROJECT_ID",
            "TALKWALKER_TOPIC_ID",
            "TALKWALKER_TIME_RANGE",
            "TALKWALKER_TIMEZONE",
            "TALKWALKER_SORT_BY",
            "TALKWALKER_SORT_ORDER",
            "TALKWALKER_HIGHLIGHT",
            "TALKWALKER_FILTER_ID",
            "TALKWALKER_CHANNEL_ID",
            "TALKWALKER_PANEL_ID",
            "TALKWALKER_DATASET_ID",
        ),
        path_params={"project_id": "TALKWALKER_PROJECT_ID"},
        notes="Advanced Search API. Uses project search endpoint when TALKWALKER_PROJECT_ID is set.",
    ),
    "meltwater": ProviderSpec(
        provider_id="meltwater",
        display_name="Meltwater",
        docs_url="https://developer.meltwater.com/docs/meltwater-api/listening/searching-mentions/",
        feature_key="FOXBOO_SIGNAL_ENABLE_PROVIDER_MELTWATER",
        base_url_key="MELTWATER_API_BASE_URL",
        token_key="MELTWATER_ACCESS_TOKEN",
        endpoint_key="MELTWATER_SEARCH_ENDPOINT",
        method_key="MELTWATER_SEARCH_METHOD",
        default_base_url="https://api.meltwater.com",
        endpoint_template="/v3/search/{saved_search_id}",
        default_method="POST",
        token_placement="apikey_header",
        required_env_keys=("MELTWATER_SAVED_SEARCH_ID",),
        optional_env_keys=(
            "MELTWATER_DEFAULT_WINDOW_DAYS",
            "MELTWATER_DEFAULT_PAGE",
            "MELTWATER_TIMEZONE",
            "MELTWATER_TEMPLATE",
            "MELTWATER_SORT_BY",
            "MELTWATER_SORT_ORDER",
            "MELTWATER_SOURCES",
            "MELTWATER_LANGUAGES",
            "MELTWATER_COUNTRIES",
            "MELTWATER_SENTIMENTS",
            "MELTWATER_KEYWORDS",
            "MELTWATER_FILTER_SET_ID",
        ),
        path_params={"saved_search_id": "MELTWATER_SAVED_SEARCH_ID"},
        notes="Listening Search Mentions endpoint. Requires a saved search id and time window.",
    ),
    "sprinklr": ProviderSpec(
        provider_id="sprinklr",
        display_name="Sprinklr",
        docs_url="https://www.sprinklr.com/help/articles/platform-modules/the-sprinklr-apis/633c5c2359534970b26f96ae/",
        feature_key="FOXBOO_SIGNAL_ENABLE_PROVIDER_SPRINKLR",
        base_url_key="SPRINKLR_API_BASE_URL",
        token_key="SPRINKLR_ACCESS_TOKEN",
        endpoint_key="SPRINKLR_SEARCH_ENDPOINT",
        method_key="SPRINKLR_SEARCH_METHOD",
        token_placement="bearer_header",
        requires_public_contract_endpoint=True,
        optional_env_keys=("SPRINKLR_ENVIRONMENT", "SPRINKLR_TOPIC_ID", "SPRINKLR_REPORT_ID"),
        path_params={
            "env": "SPRINKLR_ENVIRONMENT",
            "topic_id": "SPRINKLR_TOPIC_ID",
            "report_id": "SPRINKLR_REPORT_ID",
        },
        notes=(
            "Base URL is environment-specific. Endpoint must come from the tenant API "
            "contract before live use."
        ),
    ),
    "brand24": ProviderSpec(
        provider_id="brand24",
        display_name="Brand24",
        docs_url="https://brand24.com/what-is-brand24/",
        feature_key="FOXBOO_SIGNAL_ENABLE_PROVIDER_BRAND24",
        base_url_key="BRAND24_API_BASE_URL",
        token_key="BRAND24_ACCESS_TOKEN",
        endpoint_key="BRAND24_SEARCH_ENDPOINT",
        method_key="BRAND24_SEARCH_METHOD",
        token_placement="bearer_header",
        requires_public_contract_endpoint=True,
        optional_env_keys=("BRAND24_PROJECT_ID", "BRAND24_QUERY_ID"),
        path_params={"project_id": "BRAND24_PROJECT_ID", "query_id": "BRAND24_QUERY_ID"},
        notes="Use the account API endpoint if available, or the Brand24 MCP/OAuth path for assistant access.",
    ),
}


def normalize_provider_name(provider: str) -> str:
    """Normalize aliases into provider IDs used by the adapter registry."""
    normalized = provider.strip().lower().replace(" ", "_").replace("-", "_")
    return {"brand_24": "brand24", "brandwatch_consumer_research": "brandwatch"}.get(normalized, normalized)


def provider_connection_rows(env: dict[str, str]) -> list[dict[str, Any]]:
    """Return redacted readiness rows for provider adapters."""
    rows: list[dict[str, Any]] = []
    for spec in PROVIDER_SPECS.values():
        required = _required_keys(spec)
        configured = [key for key in required if _has_value(env.get(key))]
        missing = [key for key in required if key not in configured]
        unresolved = _unresolved_endpoint_placeholders(spec, env)
        if spec.provider_id == "brandwatch" and not (
            _has_value(env.get("BRANDWATCH_QUERY_ID")) or _has_value(env.get("BRANDWATCH_QUERY_GROUP_ID"))
        ):
            missing.append("BRANDWATCH_QUERY_ID or BRANDWATCH_QUERY_GROUP_ID")
        missing.extend(f"{placeholder} -> {env_key}" for placeholder, env_key in unresolved.items())
        enabled = _truthy(env.get(spec.feature_key))
        contract_blocked = _contract_endpoint_blocked(spec, env)
        if contract_blocked and spec.endpoint_key not in missing:
            missing.append(spec.endpoint_key)
        base_url_error = _provider_base_url_error(spec, env)
        if base_url_error:
            missing.append(base_url_error)
        rows.append(
            {
                "provider_id": spec.provider_id,
                "provider": spec.display_name,
                "status": _status(
                    configured=configured,
                    missing=missing,
                    enabled=enabled,
                    contract_blocked=contract_blocked,
                ),
                "enabled": enabled,
                "feature_key": spec.feature_key,
                "required_keys": required,
                "configured_keys": configured,
                "missing_keys": missing,
                "base_url_error": base_url_error,
                "unresolved_placeholders": unresolved,
                "endpoint_template": _endpoint_template(spec, env),
                "endpoint_key": spec.endpoint_key,
                "method_key": spec.method_key,
                "auth_mode": spec.token_placement,
                "path_params": spec.path_params,
                "writable_keys": provider_writable_keys(spec.provider_id),
                "credential_keys": [spec.token_key],
                "docs": spec.docs_url,
                "notes": spec.notes,
            }
        )
    return rows


def provider_writable_keys(provider: str) -> list[str]:
    """Return local `.env` keys the dashboard may write for one provider."""
    spec = PROVIDER_SPECS[normalize_provider_name(provider)]
    return _ordered_unique(
        [
            spec.feature_key,
            spec.base_url_key,
            spec.token_key,
            spec.endpoint_key,
            spec.method_key,
            *spec.required_env_keys,
            *spec.optional_env_keys,
            *spec.path_params.values(),
        ]
    )


def fetch_provider_items(
    request: ProviderPullRequest,
    env: dict[str, str],
    *,
    client_factory: Callable[..., httpx.Client] = httpx.Client,
) -> SocialFetchResult:
    """Fetch and normalize provider mentions from a configured REST endpoint."""
    provider = normalize_provider_name(request.provider)
    spec = PROVIDER_SPECS.get(provider)
    if not spec:
        raise ValueError(f"Unsupported provider adapter: {request.provider}")
    base_url = env.get(spec.base_url_key) or spec.default_base_url
    if not base_url:
        base_url = _required(env, spec.base_url_key)
    _validate_provider_base_url(base_url, spec, resolve_dns=True)
    token = _required(env, spec.token_key)
    endpoint_template = _endpoint_template(spec, env)
    if not endpoint_template:
        raise ValueError(f"{spec.display_name} requires {spec.endpoint_key} from the vendor API contract")
    endpoint = _resolve_endpoint_template(spec, endpoint_template, env)
    method = (env.get(spec.method_key) or spec.default_method).upper()
    if method not in {"GET", "POST"}:
        raise ValueError(f"{spec.method_key} must be GET or POST")
    url = _join_url(base_url, endpoint)
    params = _request_payload(request, spec, env)
    headers = _auth_headers(spec, env, token)
    timeout_seconds = float(env.get("PROVIDER_ADAPTER_TIMEOUT_SECONDS") or 30)
    client_kwargs: dict[str, Any] = {"timeout": timeout_seconds}
    if client_factory is httpx.Client:
        client_kwargs["trust_env"] = False
    try:
        with client_factory(**client_kwargs) as client:
            if spec.token_placement == "query_access_token":
                params["access_token"] = token
            if method == "POST":
                response = client.post(url, json=params, headers=headers)
            else:
                response = client.get(url, params=params, headers=headers)
            response.raise_for_status()
            payload = response.json()
    except Exception as exc:
        raise RuntimeError(redact_secrets(f"{spec.display_name} adapter request failed: {exc}")) from exc

    rows = _extract_rows(payload)
    items = [_provider_item(row, spec=spec, query=request.query) for row in rows[: request.max_results]]
    return SocialFetchResult(
        items=[item for item in items if item.text],
        next_cursor=_provider_next_cursor(payload, spec=spec, request=request),
        warnings=_payload_warnings(payload),
    )


def _request_payload(request: ProviderPullRequest, spec: ProviderSpec, env: dict[str, str]) -> dict[str, Any]:
    if spec.provider_id == "brandwatch":
        since, until = _provider_window(request, env, prefix="BRANDWATCH")
        query_group_id = env.get("BRANDWATCH_QUERY_GROUP_ID")
        query_id = env.get("BRANDWATCH_QUERY_ID") or (request.query if request.query.isdigit() else None)
        if not query_id and not query_group_id:
            raise ValueError("Brandwatch requires BRANDWATCH_QUERY_ID or BRANDWATCH_QUERY_GROUP_ID")
        cursor_state = decode_provider_cursor("brandwatch", request.cursor)
        payload = {
            "queryId": query_id,
            "queryGroupId": query_group_id,
            "startDate": since,
            "endDate": until,
            "pageSize": min(request.max_results, 5000),
            "page": _cursor_int(
                cursor_state.get("page"),
                default=int(env.get("BRANDWATCH_DEFAULT_PAGE") or 0),
                field_name="brandwatch page",
            ),
            "orderBy": env.get("BRANDWATCH_ORDER_BY") or "date",
            "orderDirection": env.get("BRANDWATCH_ORDER_DIRECTION") or "desc",
        }
    elif spec.provider_id == "talkwalker":
        cursor_state = decode_provider_cursor("talkwalker", request.cursor)
        payload = {
            "q": request.query,
            "hpp": min(request.max_results, 500),
            "offset": _cursor_int(cursor_state.get("offset"), default=0, field_name="talkwalker offset"),
            "sort_by": env.get("TALKWALKER_SORT_BY") or "trending_score",
            "sort_order": env.get("TALKWALKER_SORT_ORDER") or "desc",
            "hl": env.get("TALKWALKER_HIGHLIGHT") or "false",
            "pretty": "false",
            "time_range": env.get("TALKWALKER_TIME_RANGE"),
            "timezone": env.get("TALKWALKER_TIMEZONE"),
            "topic": env.get("TALKWALKER_TOPIC_ID"),
            "filter": env.get("TALKWALKER_FILTER_ID"),
            "channel": env.get("TALKWALKER_CHANNEL_ID"),
            "panel": env.get("TALKWALKER_PANEL_ID"),
            "dataset": env.get("TALKWALKER_DATASET_ID"),
        }
    elif spec.provider_id == "meltwater":
        since, until = _provider_window(request, env, prefix="MELTWATER")
        cursor_state = decode_provider_cursor("meltwater", request.cursor)
        payload = {
            "start": since,
            "end": until,
            "page": _cursor_int(
                cursor_state.get("page"),
                default=int(env.get("MELTWATER_DEFAULT_PAGE") or 1),
                field_name="meltwater page",
            ),
            "page_size": min(request.max_results, 100),
            "sort_by": env.get("MELTWATER_SORT_BY") or "date",
            "sort_order": env.get("MELTWATER_SORT_ORDER") or "desc",
            "tz": env.get("MELTWATER_TIMEZONE") or "UTC",
            "template": {"name": env.get("MELTWATER_TEMPLATE") or "api.json"},
            "sources": _csv(env.get("MELTWATER_SOURCES")),
            "languages": _csv(env.get("MELTWATER_LANGUAGES")),
            "countries": _csv(env.get("MELTWATER_COUNTRIES")),
            "sentiments": _csv(env.get("MELTWATER_SENTIMENTS")),
            "keywords": _csv(env.get("MELTWATER_KEYWORDS")) or ([request.query] if request.query else []),
            "filter_set": env.get("MELTWATER_FILTER_SET_ID"),
        }
    else:
        payload = {
            "q": request.query,
            "query": request.query,
            "limit": request.max_results,
            "max_results": request.max_results,
            "cursor": request.cursor,
            "since": request.since,
            "until": request.until,
        }
        for placeholder, env_key in spec.path_params.items():
            if _has_value(env.get(env_key)):
                payload[placeholder] = env[env_key]
    for key, value in request.provider_params.items():
        if value not in (None, "", [], {}):
            payload[key] = value
    return _strip_empty(payload)


def encode_provider_cursor(provider: str, fields: dict[str, Any]) -> str:
    """Encode provider-specific resume data into one source snapshot cursor value."""
    provider_id = normalize_provider_name(provider)
    allowed = PROVIDER_CURSOR_FIELDS.get(provider_id)
    if not allowed:
        raise ValueError(f"Unsupported provider cursor codec: {provider}")
    payload = {
        key: value
        for key, value in fields.items()
        if key in allowed and value is not None and value != "" and value != [] and value != {}
    }
    if not payload:
        raise ValueError("Provider cursor payload must include at least one resume field")
    payload["provider"] = provider_id
    rendered = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    encoded = base64.urlsafe_b64encode(rendered).decode("ascii").rstrip("=")
    return f"{PROVIDER_CURSOR_PREFIX}{encoded}"


def decode_provider_cursor(provider: str, cursor: str | None) -> dict[str, Any]:
    """Decode provider-specific cursor state, accepting legacy numeric cursors."""
    provider_id = normalize_provider_name(provider)
    allowed = PROVIDER_CURSOR_FIELDS.get(provider_id)
    if not allowed:
        raise ValueError(f"Unsupported provider cursor codec: {provider}")
    if not cursor:
        return {}
    if not cursor.startswith(PROVIDER_CURSOR_PREFIX):
        return _legacy_provider_cursor(provider_id, cursor)
    encoded = cursor.removeprefix(PROVIDER_CURSOR_PREFIX)
    padded = encoded + "=" * (-len(encoded) % 4)
    try:
        payload = json.loads(base64.urlsafe_b64decode(padded).decode("utf-8"))
    except (binascii.Error, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Provider cursor payload is not valid") from exc
    if not isinstance(payload, dict) or payload.get("provider") != provider_id:
        raise ValueError("Provider cursor provider does not match the requested provider")
    return {key: value for key, value in payload.items() if key in allowed}


def _provider_next_cursor(
    payload: Any,
    *,
    spec: ProviderSpec,
    request: ProviderPullRequest,
) -> str | None:
    if not isinstance(payload, dict):
        return None
    if spec.provider_id == "brandwatch":
        current_page = _cursor_int(
            decode_provider_cursor("brandwatch", request.cursor).get("page"),
            default=0,
            field_name="brandwatch page",
        )
        raw = _first(payload, ["next_cursor", "nextCursor", "cursor", "next", "nextPageToken"])
        next_page = _int_path(payload, ["next_page", "nextPage", "pagination.next_page", "page.next"])
        values: dict[str, Any] = {}
        if next_page is not None:
            values["page"] = next_page
        elif raw:
            values["page"] = current_page + 1
        if raw:
            values["cursor"] = str(raw)
        return encode_provider_cursor("brandwatch", values) if values else None
    if spec.provider_id == "talkwalker":
        raw = _path_first(payload, ["pagination.next", "next", "next_cursor", "nextCursor", "cursor"])
        offset = _talkwalker_next_offset(raw)
        if offset is None:
            offset = _int_path(payload, ["next_offset", "nextOffset", "pagination.next_offset"])
        values = {}
        if offset is not None:
            values["offset"] = offset
        if raw:
            values["next"] = str(raw)
        return encode_provider_cursor("talkwalker", values) if values else None
    if spec.provider_id == "meltwater":
        raw = _path_first(payload, ["pagination.next", "next", "next_cursor", "nextCursor", "cursor"])
        page = _meltwater_next_page(raw)
        if page is None:
            page = _int_path(payload, ["next_page", "nextPage", "pagination.next_page", "result.next_page"])
        values = {}
        if page is not None:
            values["page"] = page
        if raw:
            values["cursor"] = str(raw)
        return encode_provider_cursor("meltwater", values) if values else None
    return _first(payload, ["next_cursor", "nextCursor", "cursor", "next", "nextPageToken"])


def _legacy_provider_cursor(provider: str, cursor: str) -> dict[str, Any]:
    if provider == "brandwatch":
        return {"page": int(cursor)} if cursor.isdigit() else {"cursor": cursor}
    if provider == "talkwalker":
        return {"offset": int(cursor)} if cursor.isdigit() else {"cursor": cursor}
    if provider == "meltwater":
        return {"page": int(cursor)} if cursor.isdigit() else {"cursor": cursor}
    return {"cursor": cursor}


def _cursor_int(value: Any, *, default: int, field_name: str) -> int:
    if value in (None, ""):
        return default
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{field_name} cursor value must be an integer") from exc


def _int_path(payload: dict[str, Any], paths: list[str]) -> int | None:
    value = _path_first(payload, paths)
    if value in (None, ""):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _talkwalker_next_offset(raw: Any) -> int | None:
    if not raw:
        return None
    query = parse_qs(urlsplit(str(raw)).query)
    for key in ("offset", "start"):
        values = query.get(key)
        if not values:
            continue
        try:
            return int(values[0])
        except ValueError:
            return None
    return None


def _meltwater_next_page(raw: Any) -> int | None:
    if not raw:
        return None
    query = parse_qs(urlsplit(str(raw)).query)
    values = query.get("page")
    if not values:
        return None
    try:
        return int(values[0])
    except ValueError:
        return None


def _provider_item(row: dict[str, Any], *, spec: ProviderSpec, query: str) -> SocialItem:
    text = str(
        _path_first(
            row,
            [
                "text",
                "fullText",
                "snippet",
                "content.body",
                "content.opening_text",
                "content.text",
                "content",
                "data.content",
                "data.title",
                "body",
                "message",
                "summary",
                "title",
            ],
        )
        or ""
    )
    external_id = _path_first(
        row,
        ["id", "external_id", "externalId", "document_id", "documentId", "uuid", "guid", "data.url"],
    )
    platform = _path_first(
        row,
        [
            "platform",
            "network",
            "pageTypeName",
            "pageType",
            "source.type",
            "source.name",
            "source_type",
            "data.source_type",
            "channel",
        ],
    )
    url = _path_first(row, ["url", "permalink", "link", "source_url", "sourceUrl", "content.url", "data.url"])
    published_at = _path_first(
        row,
        [
            "published_at",
            "publishedAt",
            "published",
            "published_date",
            "date",
            "content.published_date",
            "data.published",
            "created_at",
            "createdAt",
            "timestamp",
        ],
    )
    author = _path_first(
        row,
        [
            "author",
            "author.name",
            "author.handle",
            "author_name",
            "authorName",
            "username",
            "creator",
            "screen_name",
            "data.extra_author_attributes.name",
        ],
    )
    if isinstance(author, dict):
        author = _first(author, ["name", "username", "handle", "id"])
    metadata = _strip_empty(
        {
            "provider": spec.provider_id,
            "query": query,
            "language": _path_first(row, ["language", "lang", "enrichments.language_code", "data.lang"]),
            "sentiment": _path_first(row, ["sentiment", "sentiment_label", "sentimentLabel", "enrichments.sentiment"]),
            "location": _path_first(row, ["location", "country", "region", "place", "location.name"]),
            "hashtags": _tags(row),
            "domain": _path_first(row, ["domain", "site", "host", "source.name"]),
            "trending_score": _path_first(row, ["trending_score", "data.trending_score"]),
        }
    )
    return SocialItem(
        platform=str(platform or spec.provider_id),
        external_id=str(external_id) if external_id is not None else None,
        url=str(url) if url else None,
        title=str(_path_first(row, ["title", "headline", "content.title", "data.title"]) or "") or None,
        text=text,
        content_type="provider_mention",
        published_at=str(published_at) if published_at else None,
        author=str(author) if author else None,
        engagement=_engagement(row),
        raw=row,
        metadata=metadata,
    )


def _auth_headers(spec: ProviderSpec, env: dict[str, str], token: str) -> dict[str, str]:
    auth_mode = (env.get(f"{spec.provider_id.upper()}_AUTH_MODE") or "bearer").lower()
    headers = {"Accept": "application/json", "User-Agent": "foxboo-signal/0.1"}
    if spec.token_placement == "query_access_token":
        return headers
    if spec.token_placement == "apikey_header" or auth_mode == "apikey":
        headers["apikey"] = token
    elif auth_mode == "x_api_key":
        headers["X-API-Key"] = token
    elif auth_mode == "api_key":
        headers["Authorization"] = token
    else:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _extract_rows(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return [row for row in payload if isinstance(row, dict)]
    if not isinstance(payload, dict):
        return []
    for key in ("items", "results", "mentions", "documents", "posts", "data", "content", "result_content", "result"):
        value = payload.get(key)
        if isinstance(value, list):
            return [row for row in value if isinstance(row, dict)]
        if isinstance(value, dict):
            nested = _extract_rows(value)
            if nested:
                return nested
    if any(payload.get(key) for key in ("text", "content", "body", "message", "snippet", "title")):
        return [payload]
    return []


def _payload_warnings(payload: Any) -> list[str]:
    if not isinstance(payload, dict):
        return []
    warnings = payload.get("warnings") or payload.get("warning")
    if isinstance(warnings, list):
        return [str(item) for item in warnings]
    if isinstance(warnings, str):
        return [warnings]
    return []


def _engagement(row: dict[str, Any]) -> dict[str, Any]:
    metrics = row.get("engagement") or row.get("metrics") or row.get("statistics") or row.get("metrics_json") or {}
    nested_metrics = _path_first(row, ["data.engagement", "content.metrics"])
    if isinstance(nested_metrics, dict):
        metrics = metrics | nested_metrics
    if not isinstance(metrics, dict):
        metrics = {}
    for key in (
        "likes",
        "like_count",
        "shares",
        "share_count",
        "comments",
        "comment_count",
        "reposts",
        "views",
        "view_count",
        "reach",
        "impressions",
        "interactions",
        "impact",
        "trending_score",
        "facebookShares",
        "facebookLikes",
        "twitterRetweets",
        "twitterFollowers",
        "instagramLikeCount",
        "youtubeViews",
        "social_echo",
    ):
        value = _path_first(row, [key, f"data.{key}"])
        if value is not None and key not in metrics:
            metrics[key] = value
    return _strip_empty(metrics)


def _tags(row: dict[str, Any]) -> list[str]:
    values = (
        row.get("hashtags")
        or row.get("tags")
        or row.get("keywords")
        or _path_first(row, ["custom.tags", "tags_internal", "tags_customer", "data.tags"])
        or []
    )
    if isinstance(values, str):
        return [part.strip() for part in values.split(",") if part.strip()]
    if isinstance(values, list):
        result: list[str] = []
        for value in values:
            if isinstance(value, dict):
                label = _first(value, ["name", "tag", "label", "value"])
                if label:
                    result.append(str(label))
            elif value:
                result.append(str(value))
        return result
    return []


def _first(source: dict[str, Any], keys: list[str]) -> Any:
    for key in keys:
        if key in source and source[key] not in (None, "", [], {}):
            return source[key]
    return None


def _path_first(source: dict[str, Any], paths: list[str]) -> Any:
    for path in paths:
        value: Any = source
        for part in path.split("."):
            if not isinstance(value, dict) or part not in value:
                value = None
                break
            value = value[part]
        if value not in (None, "", [], {}):
            return value
    return None


def _strip_empty(values: dict[str, Any]) -> dict[str, Any]:
    return {
        key: value
        for key, value in values.items()
        if value is not None and value != "" and value != [] and value != {}
    }


def _required_keys(spec: ProviderSpec) -> list[str]:
    keys = [spec.token_key, *spec.required_env_keys]
    if not spec.default_base_url:
        keys.append(spec.base_url_key)
    if spec.requires_public_contract_endpoint:
        keys.append(spec.endpoint_key)
    return _ordered_unique(keys)


def _required(env: dict[str, str], key: str) -> str:
    value = (env.get(key) or "").strip()
    if not value:
        raise ValueError(f"Missing required provider setting: {key}")
    return value


def _join_url(base_url: str, endpoint: str) -> str:
    base = base_url.rstrip("/") + "/"
    return urljoin(base, endpoint.lstrip("/"))


def _provider_base_url_error(spec: ProviderSpec, env: dict[str, str]) -> str | None:
    base_url = env.get(spec.base_url_key) or spec.default_base_url
    if not base_url:
        return None
    try:
        _validate_provider_base_url(base_url, spec, resolve_dns=False)
    except ValueError as exc:
        return str(exc)
    return None


def _validate_provider_base_url(base_url: str, spec: ProviderSpec, *, resolve_dns: bool = False) -> None:
    parsed = urlsplit(base_url)
    if parsed.scheme.lower() != "https":
        raise ValueError(f"{spec.base_url_key} must use https")
    if parsed.username or parsed.password:
        raise ValueError(f"{spec.base_url_key} must not contain credentials")
    host = (parsed.hostname or "").lower().rstrip(".")
    if not host:
        raise ValueError(f"{spec.base_url_key} must include a host")
    if host in {"localhost", "localhost.localdomain", "169.254.169.254", "metadata.google.internal"}:
        raise ValueError(f"{spec.base_url_key} must not point to localhost or metadata hosts")
    try:
        ip = ip_address(host)
    except ValueError:
        if resolve_dns:
            _validate_provider_dns(host, spec)
        return
    if _blocked_ip(ip):
        raise ValueError(f"{spec.base_url_key} must not point to private or local networks")


def _validate_provider_dns(host: str, spec: ProviderSpec) -> None:
    try:
        records = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    except socket.gaierror:
        return
    for record in records:
        ip = ip_address(record[4][0])
        if _blocked_ip(ip):
            raise ValueError(f"{spec.base_url_key} resolved to a private or local network")


def _blocked_ip(ip: Any) -> bool:
    mapped = getattr(ip, "ipv4_mapped", None)
    if mapped is not None:
        return _blocked_ip(mapped)
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_reserved
        or ip.is_multicast
        or ip.is_unspecified
    )


def _contract_endpoint_blocked(spec: ProviderSpec, env: dict[str, str]) -> bool:
    if not spec.requires_public_contract_endpoint:
        return False
    endpoint = _endpoint_template(spec, env)
    if not endpoint:
        return True
    return _normal_endpoint(endpoint) in GENERIC_CONTRACT_PLACEHOLDER_ENDPOINTS


def _endpoint_template(spec: ProviderSpec, env: dict[str, str]) -> str:
    endpoint = env.get(spec.endpoint_key) or spec.endpoint_template
    if spec.provider_id == "talkwalker" and env.get("TALKWALKER_PROJECT_ID") and not env.get(spec.endpoint_key):
        return "/api/v1/search/p/{project_id}/results"
    return endpoint


def _resolve_endpoint_template(spec: ProviderSpec, endpoint: str, env: dict[str, str]) -> str:
    if _contract_endpoint_blocked(spec, env):
        raise ValueError(f"{spec.display_name} requires {spec.endpoint_key} from the vendor API contract")
    missing = _unresolved_endpoint_placeholders(spec, env, endpoint=endpoint)
    if missing:
        details = ", ".join(f"{placeholder} ({env_key})" for placeholder, env_key in missing.items())
        raise ValueError(f"{spec.display_name} endpoint template has unresolved placeholders: {details}")
    return endpoint.format(**_endpoint_values(spec, endpoint, env))


def _unresolved_endpoint_placeholders(
    spec: ProviderSpec,
    env: dict[str, str],
    *,
    endpoint: str | None = None,
) -> dict[str, str]:
    template = endpoint if endpoint is not None else _endpoint_template(spec, env)
    missing: dict[str, str] = {}
    for placeholder in _template_placeholders(template):
        env_key = spec.path_params.get(placeholder)
        if not env_key:
            missing[placeholder] = "no env mapping"
            continue
        if not _has_value(env.get(env_key)):
            missing[placeholder] = env_key
    return missing


def _endpoint_values(spec: ProviderSpec, endpoint: str, env: dict[str, str]) -> dict[str, str]:
    values: dict[str, str] = {}
    for placeholder in _template_placeholders(endpoint):
        env_key = spec.path_params[placeholder]
        values[placeholder] = _required(env, env_key)
    return values


def _template_placeholders(value: str) -> list[str]:
    return [
        field_name
        for _, field_name, _, _ in string.Formatter().parse(value)
        if field_name
    ]


def _normal_endpoint(value: str) -> str:
    endpoint = value.strip()
    if not endpoint.startswith("/"):
        endpoint = f"/{endpoint}"
    return endpoint.rstrip("/") or "/"


def _provider_window(
    request: ProviderPullRequest,
    env: dict[str, str],
    *,
    prefix: str,
) -> tuple[str, str]:
    if request.since and request.until:
        return request.since, request.until
    now = datetime.now(UTC).replace(microsecond=0)
    days = int(env.get(f"{prefix}_DEFAULT_WINDOW_DAYS") or 7)
    since = request.since or (now - timedelta(days=days)).isoformat().replace("+00:00", "Z")
    until = request.until or now.isoformat().replace("+00:00", "Z")
    return since, until


def _csv(value: str | None) -> list[str]:
    return [part.strip() for part in (value or "").split(",") if part.strip()]


def _ordered_unique(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if value in seen:
            continue
        seen.add(value)
        result.append(value)
    return result


def _status(
    *,
    configured: list[str],
    missing: list[str],
    enabled: bool,
    contract_blocked: bool = False,
) -> str:
    if contract_blocked:
        return "blocked_missing_endpoint_contract"
    if not missing:
        return "configured" if enabled else "configured_pending_enable"
    if configured:
        return "partial"
    return "not_configured"


def _has_value(value: str | None) -> bool:
    return bool(value and value.strip())


def _truthy(value: str | None) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}
