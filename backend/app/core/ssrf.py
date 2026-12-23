"""SSRF protection for outbound AI (Ollama) requests.

Validates AI endpoint URLs and performs DNS-safe HTTP requests that connect
directly to a pre-validated IP address. This prevents server-side request
forgery against internal/private networks and eliminates DNS rebinding
between the lookup and the actual connection.

Security policy
---------------
* Allowed schemes: http and https only.
* Safe ports: 80, 443, 11434 (configurable via SAFE_PORTS).
* In production (APP_ENV=production): loopback, private (RFC 1918 / unique
  local), link-local, multicast, reserved and unspecified addresses are
  rejected for both IPv4 and IPv6.
* In development: loopback (localhost) is preserved so local Ollama works;
  every other dangerous address class is still rejected.
* Hostnames are resolved and EVERY resolved IP address is validated before a
  connection is opened. The connection is made directly to a validated IP
  (the OS is not allowed to re-resolve at connect time), so DNS rebinding
  cannot redirect the request to an internal address.
* Redirects are not followed (allow_redirects equivalent = False).
* Errors are generic: no internal addresses, ports or stack details leak.

Required environment variables / settings
-----------------------------------------
APP_ENV=production   -> strict private/loopback rejection.
APP_ENV=development  -> localhost loopback allowed (default).
AI_URL               -> user-supplied Ollama endpoint (settings.ai_url).
SAFE_PORTS           -> module constant {80, 443, 11434}; adjust here if needed.

Notes / limitations
-------------------
The stock OllamaClient used `requests`, which re-resolves DNS at connect time
and follows redirects. This module replaces that with a direct-connection
client built on http.client + ssl. HTTPS certificate verification still uses
the original hostname via server_hostname (SNI), while the TCP connection goes
to the validated IP. The stock `requests` library is no longer used for AI
outbound requests.
"""

from __future__ import annotations

import http.client
import ipaddress
import json
import socket
import ssl
from typing import Any, Optional
from urllib.parse import urlparse

ALLOWED_SCHEMES = {"http", "https"}

# Safe outbound ports for AI endpoints. Extend here if a new port is needed.
SAFE_PORTS = {80, 443, 11434}

DEFAULT_HTTP_PORT = 80
DEFAULT_HTTPS_PORT = 443


class SSRFError(ValueError):
    """Raised when a URL fails SSRF policy. Message is generic and safe."""


def _dangerous_ip(ip: ipaddress._BaseAddress) -> bool:
    """True for loopback, private, link-local, multicast, reserved, unspecified."""
    return (
        ip.is_loopback
        or ip.is_private
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def _parse_host_port(url: str) -> tuple[str, str, int]:
    parsed = urlparse(url)
    scheme = (parsed.scheme or "").lower()
    if scheme not in ALLOWED_SCHEMES:
        raise SSRFError("Seules les schemes http et https sont autorisees.")
    hostname = parsed.hostname
    if not hostname:
        raise SSRFError("URL IA invalide: hote manquant.")
    port = parsed.port
    if port is None:
        port = DEFAULT_HTTPS_PORT if scheme == "https" else DEFAULT_HTTP_PORT
    if port not in SAFE_PORTS:
        raise SSRFError(f"Port {port} non autorise.")
    return scheme, hostname, port


def validate_url(url: str, *, is_production: bool) -> str:
    """Validate an AI endpoint URL against SSRF policy.

    IP literals are validated directly (no DNS needed). Hostnames pass format
    checks here; full DNS resolution and per-address validation happen
    immediately before connecting in :func:`safe_request`.

    Returns the url unchanged when valid. Raises SSRFError otherwise.
    """
    _scheme, hostname, _port = _parse_host_port(url)

    try:
        ip = ipaddress.ip_address(hostname)
    except ValueError:
        ip = None

    if ip is not None:
        if _dangerous_ip(ip) and not (not is_production and ip.is_loopback):
            raise SSRFError("Adresse IP non autorisee.")
        return url

    # Hostname: DNS is deferred to connect time. Reject empty / malformed only.
    if len(hostname) > 255 or any(ord(c) < 32 for c in hostname):
        raise SSRFError("URL IA invalide: hote incorrect.")
    return url


class _SafeResponse:
    """Minimal requests-compatible response wrapping http.client."""

    def __init__(self, status_code: int, text: str, headers: dict) -> None:
        self.status_code = status_code
        self.text = text
        self.headers = headers or {}
        self._json: Any = None

    def json(self) -> Any:
        if self._json is None:
            self._json = json.loads(self.text)
        return self._json

    def raise_for_status(self) -> None:
        if 400 <= self.status_code < 600:
            raise http.client.HTTPException(f"HTTP {self.status_code}")


def _build_addrinfo(ip: str, port: int, family: int) -> list:
    if family == socket.AF_INET6:
        sockaddr = (ip, port, 0, 0)
    else:
        sockaddr = (ip, port)
    return [(family, socket.SOCK_STREAM, 6, "", sockaddr)]


def safe_request(
    method: str,
    url: str,
    *,
    is_production: bool,
    timeout: float = 10.0,
    headers: Optional[dict] = None,
    json_body: Optional[dict] = None,
) -> _SafeResponse:
    """Perform an HTTP request with SSRF protection.

    Resolves the hostname, validates every resolved IP address, then connects
    directly to the first safe IP. Redirects are not followed.
    """
    scheme, hostname, port = _parse_host_port(url)

    try:
        infos = socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)
    except (socket.gaierror, OSError):
        raise SSRFError("Impossible de joindre le point de terminaison IA.")

    safe_ips: list[ipaddress._BaseAddress] = []
    for family, _type, _proto, _canon, sockaddr in infos:
        ip_str = sockaddr[0]
        try:
            ip = ipaddress.ip_address(ip_str)
        except ValueError:
            continue
        if _dangerous_ip(ip):
            if is_production or not ip.is_loopback:
                raise SSRFError("Adresse IP non autorisee.")
        safe_ips.append(ip)

    if not safe_ips:
        raise SSRFError("Impossible de joindre le point de terminaison IA.")

    target_ip = safe_ips[0]
    target_host = str(target_ip)

    parsed = urlparse(url)
    path = parsed.path or "/"
    if parsed.query:
        path += "?" + parsed.query

    request_headers = {"Host": hostname, "Accept": "*/*", "Connection": "close"}
    if headers:
        request_headers.update(headers)

    body: Optional[bytes] = None
    if json_body is not None:
        body = json.dumps(json_body).encode("utf-8")
        request_headers["Content-Type"] = "application/json"
        request_headers["Content-Length"] = str(len(body))

    conn_kwargs: dict = {"timeout": timeout}
    if scheme == "https":
        context = ssl.create_default_context()
        conn: http.client.HTTPConnection = http.client.HTTPSConnection(  # type: ignore[arg-type]
            target_host, port, context=context, server_hostname=hostname, **conn_kwargs
        )
    else:
        conn = http.client.HTTPConnection(target_host, port, **conn_kwargs)

    try:
        conn.request(method, path, body=body, headers=request_headers)
        resp = conn.getresponse()
        text = resp.read().decode("utf-8", errors="replace")
        return _SafeResponse(resp.status, text, dict(resp.getheaders()))
    finally:
        conn.close()
