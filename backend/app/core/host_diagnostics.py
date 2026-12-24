"""TEMPORARY diagnostic for TrustedHostMiddleware deployment failures.

Logs only the effective trusted-host allowlist at startup and the incoming Host
header on Starlette's "Invalid host header" rejection. Never logs environment
variables, other request headers, cookies, credentials, or secrets.
"""

from starlette.datastructures import Headers
from starlette.middleware.trustedhost import TrustedHostMiddleware
from starlette.types import Message, Receive, Scope, Send

from app.core.logging import get_logger

logger = get_logger("host_diagnostics")

_REJECTION_BODY = b"Invalid host header"
_START_TYPES = {"http.response.start", "websocket.http.response.start"}
_BODY_TYPES = {"http.response.body", "websocket.http.response.body"}


def log_effective_trusted_hosts(hosts: list[str]) -> None:
    """Log only the effective trusted-host allowlist (non-secret hostnames)."""
    logger.info(
        "trusted_hosts_effective=%s",
        ",".join(hosts),
        extra={"event": "trusted_hosts_effective"},
    )


class _RejectionLoggingSend:
    """Forward ASGI messages, logging only the Host header on host rejection."""

    def __init__(self, send: Send, host: str | None) -> None:
        self._send = send
        self._host = host if host is not None else "<missing>"
        self._status: int | None = None
        self._logged = False

    async def __call__(self, message: Message) -> None:
        if message["type"] in _START_TYPES:
            self._status = message.get("status")
        elif (
            not self._logged
            and message["type"] in _BODY_TYPES
            and self._status == 400
            and message.get("body") == _REJECTION_BODY
        ):
            self._logged = True
            logger.warning(
                "trusted_host_rejected host=%s",
                self._host,
                extra={"event": "trusted_host_rejected", "status_code": 400},
            )
        await self._send(message)


class DiagnosticTrustedHostMiddleware(TrustedHostMiddleware):
    """TrustedHostMiddleware with rejection-only Host logging; validation unchanged."""

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] in ("http", "websocket") and not self.allow_any:
            host = Headers(scope=scope).get("host")
            send = _RejectionLoggingSend(send, host)
        await super().__call__(scope, receive, send)
