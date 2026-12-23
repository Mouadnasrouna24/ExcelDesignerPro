import ipaddress

from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import settings


def peer_is_trusted(peer: str | None, trusted: list[str] | None = None) -> bool:
    """Return True only for explicitly configured proxy peers."""
    if not peer:
        return False
    if trusted is None:
        trusted = settings.trusted_proxies_list

    for entry in trusted:
        if peer == entry:
            return True
        try:
            address = ipaddress.ip_address(peer)
            network = ipaddress.ip_network(entry, strict=False)
        except ValueError:
            continue
        if address in network:
            return True
    return False


def first_valid_forwarded_ip(value: str | None) -> str | None:
    """Return the first syntactically valid IP from a comma-separated header."""
    if not value:
        return None
    for candidate in (part.strip() for part in value.split(",")):
        if not candidate:
            continue
        try:
            ipaddress.ip_address(candidate)
        except ValueError:
            continue
        return candidate
    return None


class TrustedProxyMiddleware:
    """Honor forwarded headers only when the direct peer is explicitly trusted.

    Starlette 1.x no longer ships ProxyHeadersMiddleware, so this small ASGI
    middleware implements the same boundary without trusting arbitrary clients.
    """

    def __init__(self, app: ASGIApp, trusted_hosts: list[str] | None = None) -> None:
        self.app = app
        self.trusted_hosts = trusted_hosts

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http":
            client = scope.get("client")
            peer = client[0] if client else None

            if peer_is_trusted(peer, self.trusted_hosts):
                headers = Headers(scope=scope)

                forwarded_ip = first_valid_forwarded_ip(headers.get("x-forwarded-for"))
                if forwarded_ip is None:
                    forwarded_ip = first_valid_forwarded_ip(headers.get("x-real-ip"))
                if forwarded_ip is not None:
                    port = client[1] if client and len(client) > 1 else 0
                    scope["client"] = (forwarded_ip, port)

                forwarded_proto = (headers.get("x-forwarded-proto") or "").strip().lower()
                if forwarded_proto in {"http", "https"}:
                    scope["scheme"] = forwarded_proto

        await self.app(scope, receive, send)
