"""Small public collectors with strict safety defaults."""

from __future__ import annotations

import http.client
import re
import socket
import ssl
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import httpx
from pydantic import BaseModel, Field

from foxboo_signal.core.logging import redact_secrets
from foxboo_signal.ingest.manual import ImportErrorDetail
from foxboo_signal.normalize.text import clean_text
from foxboo_signal.storage.repositories import FoxBooRepository

from .safety import UrlSafetyError, validate_public_url


class CollectResult(BaseModel):
    raw_item_id: str | None = None
    content_item_id: str | None = None
    warnings: list[str] = Field(default_factory=list)
    errors: list[ImportErrorDetail] = Field(default_factory=list)


def collect_webpage(
    repo: FoxBooRepository,
    project_id: str,
    url: str,
    *,
    source_name: str | None = None,
    enabled: bool | None = None,
    timeout_seconds: float = 10,
) -> CollectResult:
    """Fetch one allowed public page and store readable text.

    The collector does not follow redirects and it never uses cookies, browser
    profiles, CAPTCHA solvers, or authenticated sessions.
    """
    collector_enabled = bool(enabled)
    if not collector_enabled:
        return CollectResult(warnings=["Collector is disabled by configuration."])
    try:
        safe = validate_public_url(url)
    except UrlSafetyError as exc:
        return CollectResult(errors=[ImportErrorDetail(message=str(exc))])

    source = repo.get_or_create_source(
        project_id,
        source_name or safe.host,
        source_type="public_webpage",
        base_url=f"{safe.scheme}://{safe.host}",
        compliance_notes="Public HTTPS page, no redirects, no auth, no cookies.",
    )
    try:
        response = _safe_public_get(
            safe,
            timeout_seconds=timeout_seconds,
            headers={"User-Agent": "FoxBooSignal/0.1 public-source-research"},
        )
        response.raise_for_status()
        validate_public_url(str(response.url))
    except UrlSafetyError as exc:
        raw = repo.insert_raw_item(
            project_id=project_id,
            source_id=source.id,
            url=safe.url,
            status="error",
            error_message=str(exc),
            metadata={"collector": "webpage", "phase": "response_url_validation"},
        )
        return CollectResult(
            raw_item_id=raw.id,
            errors=[ImportErrorDetail(message="Webpage response URL failed safety validation")],
        )
    except (httpx.HTTPError, OSError, TimeoutError, ValueError) as exc:
        raw = repo.insert_raw_item(
            project_id=project_id,
            source_id=source.id,
            url=safe.url,
            status="error",
            error_message=redact_secrets(str(exc)),
            metadata={"collector": "webpage"},
        )
        return CollectResult(
            raw_item_id=raw.id,
            errors=[ImportErrorDetail(message="Webpage collection failed")],
        )

    text = clean_text(_html_to_text(response.text))
    raw = repo.insert_raw_item(
        project_id=project_id,
        source_id=source.id,
        url=safe.url,
        raw_text=text or None,
        raw_json={"status_code": response.status_code, "content_type": response.headers.get("content-type")},
        metadata={"collector": "webpage"},
    )
    content_id = None
    if text:
        item = repo.insert_content_item(
            project_id=project_id,
            source_id=source.id,
            raw_item_id=raw.id,
            url=safe.url,
            title=_title(response.text),
            body_text=text,
            platform="web",
            content_type="webpage",
            metadata={"collector": "webpage"},
        )
        content_id = item.id
    return CollectResult(raw_item_id=raw.id, content_item_id=content_id)


def collect_product_page(
    repo: FoxBooRepository,
    project_id: str,
    url: str,
    *,
    enabled: bool | None = None,
) -> dict[str, Any]:
    result = collect_webpage(repo, project_id, url, enabled=enabled, source_name="product_page")
    product = {"url": url, "title": None, "raw_item_id": result.raw_item_id}
    if result.content_item_id:
        item = next(
            candidate for candidate in repo.list_content_items(project_id) if candidate.id == result.content_item_id
        )
        product["title"] = item.title
        product["summary"] = item.body_text[:500]
    return {"product": product, "collection": result.model_dump()}


def disabled_collector(name: str, *, reason: str = "Credentials or source approval are not configured.") -> dict:
    """Return the standard non-crashing response for unavailable official APIs."""
    return {
        "ok": False,
        "job_id": None,
        "project_id": None,
        "collector": name,
        "warnings": [reason],
        "errors": [],
        "result": None,
    }


def _title(html: str) -> str | None:
    match = re.search(r"<title[^>]*>(.*?)</title>", html, flags=re.IGNORECASE | re.DOTALL)
    return clean_text(match.group(1)) if match else None


def _html_to_text(html: str) -> str:
    without_scripts = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.IGNORECASE | re.DOTALL)
    text = re.sub(r"<[^>]+>", " ", without_scripts)
    return text


class _SafeHttpResponse:
    def __init__(self, *, url: str, status_code: int, headers: dict[str, str], text: str) -> None:
        self.url = url
        self.status_code = status_code
        self.headers = headers
        self.text = text

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            request = httpx.Request("GET", self.url)
            response = httpx.Response(self.status_code, request=request, text=self.text)
            raise httpx.HTTPStatusError(f"HTTP status {self.status_code}", request=request, response=response)


def _safe_public_get(safe: Any, *, timeout_seconds: float, headers: dict[str, str]) -> _SafeHttpResponse:
    """Fetch HTTPS through a prevalidated, pinned public IP address."""
    parsed = urlsplit(safe.url)
    port = parsed.port or 443
    path = urlunsplit(("", "", parsed.path or "/", parsed.query, ""))
    request_headers = {"Host": safe.host, "Accept-Encoding": "identity", **headers}
    context = ssl.create_default_context()
    last_error: Exception | None = None
    for address in safe.resolved_ips:
        try:
            with socket.create_connection((address, port), timeout=timeout_seconds) as raw_socket:
                with context.wrap_socket(raw_socket, server_hostname=safe.host) as tls_socket:
                    connection = http.client.HTTPSConnection(safe.host, port=port, timeout=timeout_seconds)
                    connection.sock = tls_socket
                    try:
                        connection.request("GET", path, headers=request_headers)
                        response = connection.getresponse()
                        body = response.read(2_000_000)
                    finally:
                        connection.close()
            charset = response.headers.get_content_charset() or "utf-8"
            return _SafeHttpResponse(
                url=safe.url,
                status_code=response.status,
                headers={key.lower(): value for key, value in response.getheaders()},
                text=body.decode(charset, errors="replace"),
            )
        except Exception as exc:  # pragma: no cover - network fallback depends on live DNS routes.
            last_error = exc
    raise httpx.ConnectError(f"Public webpage connection failed: {last_error}")
