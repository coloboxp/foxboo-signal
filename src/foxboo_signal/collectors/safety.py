"""URL safety checks for public collectors and MCP tools."""

from __future__ import annotations

import ipaddress
import socket
from dataclasses import dataclass
from urllib.parse import urlsplit

CLOUD_METADATA_HOSTS = {"169.254.169.254", "metadata.google.internal"}
LOCALHOST_NAMES = {"localhost", "localhost.localdomain"}


@dataclass(frozen=True)
class UrlSafetyResult:
    url: str
    scheme: str
    host: str
    resolved_ips: tuple[str, ...] = ()


class UrlSafetyError(ValueError):
    """Raised when a URL is outside the allowed public-source policy."""


def validate_public_url(
    url: str,
    *,
    allowed_schemes: set[str] | None = None,
    allow_private: bool = False,
) -> UrlSafetyResult:
    """Validate that a URL targets a public HTTP(S) host.

    Hostnames are resolved during validation so DNS records that point at
    private, local, link-local, or reserved addresses are blocked before fetch.
    """
    allowed = allowed_schemes or {"https"}
    parsed = urlsplit(url.strip())
    if parsed.scheme.lower() not in allowed:
        raise UrlSafetyError(f"URL scheme must be one of {sorted(allowed)}")
    if parsed.username or parsed.password:
        raise UrlSafetyError("Credential-bearing URLs are blocked")
    host = (parsed.hostname or "").strip().lower().rstrip(".")
    if not host:
        raise UrlSafetyError("URL must include a host")
    if host in LOCALHOST_NAMES or host in CLOUD_METADATA_HOSTS:
        raise UrlSafetyError("Localhost and cloud metadata hosts are blocked")
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        resolved_ips = _validate_resolved_host(host, allow_private=allow_private)
        return UrlSafetyResult(url=url, scheme=parsed.scheme.lower(), host=host, resolved_ips=resolved_ips)
    if _is_blocked_ip(ip) and not allow_private:
        raise UrlSafetyError("Private, local, link-local, and reserved IP URLs are blocked")
    return UrlSafetyResult(url=url, scheme=parsed.scheme.lower(), host=host, resolved_ips=(str(ip),))


def _validate_resolved_host(host: str, *, allow_private: bool) -> tuple[str, ...]:
    try:
        records = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
    except socket.gaierror as exc:
        raise UrlSafetyError("URL host could not be resolved safely") from exc
    resolved_ips = []
    for record in records:
        address = record[4][0]
        ip = ipaddress.ip_address(address)
        if _is_blocked_ip(ip) and not allow_private:
            raise UrlSafetyError("Resolved host points to a private or local network")
        resolved_ips.append(str(ip))
    return tuple(dict.fromkeys(resolved_ips))


def _is_blocked_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    mapped = getattr(ip, "ipv4_mapped", None)
    if mapped is not None:
        return _is_blocked_ip(mapped)
    return (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_reserved
        or ip.is_multicast
        or ip.is_unspecified
    )
