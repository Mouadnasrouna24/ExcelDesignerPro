"""Request, upload, and export resource limits."""

import json

from fastapi import HTTPException, status
from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

from app.core.config import settings


class _BodyTooLarge(Exception):
    pass


async def _send_error(send: Send, status_code: int, detail: str) -> None:
    body = json.dumps({"detail": detail}, ensure_ascii=False).encode("utf-8")
    await send(
        {
            "type": "http.response.start",
            "status": status_code,
            "headers": [
                (b"content-type", b"application/json"),
                (b"content-length", str(len(body)).encode("ascii")),
                (b"connection", b"close"),
            ],
        }
    )
    await send({"type": "http.response.body", "body": body})


class RequestBodyLimitMiddleware:
    """Cap request bodies using Content-Length and streamed byte counting."""

    def __init__(self, app: ASGIApp, max_bytes: int) -> None:
        self.app = app
        self.max_bytes = max_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        detail = f"Request body too large (max {self.max_bytes} bytes)."
        headers = Headers(scope=scope)
        declared = headers.get("content-length")
        if declared is not None:
            try:
                length = int(declared)
            except ValueError:
                await _send_error(send, status.HTTP_400_BAD_REQUEST, "Invalid Content-Length header.")
                return
            if length > self.max_bytes:
                await _send_error(send, status.HTTP_413_CONTENT_TOO_LARGE, detail)
                return

        received = 0
        response_started = False

        async def limited_receive() -> dict:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > self.max_bytes:
                    raise _BodyTooLarge()
            return message

        async def tracked_send(message: dict) -> None:
            nonlocal response_started
            if message["type"] == "http.response.start":
                response_started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, tracked_send)
        except _BodyTooLarge:
            if not response_started:
                await _send_error(send, status.HTTP_413_CONTENT_TOO_LARGE, detail)


def read_upload_limited(upload, max_bytes: int | None = None) -> bytes:
    """Read at most ``max_bytes + 1`` bytes so oversized files are not retained."""
    limit = settings.max_upload_bytes if max_bytes is None else max_bytes
    declared = getattr(upload, "size", None)
    if isinstance(declared, int) and declared > limit:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Fichier trop volumineux (max {limit} octets).",
        )

    raw = upload.file.read(limit + 1)
    if len(raw) > limit:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Fichier trop volumineux (max {limit} octets).",
        )
    return raw


def enforce_selected_ids(ids: list | None) -> None:
    """Reject excessive ID selections before building large SQL IN clauses."""
    if ids is None:
        return
    limit = settings.max_export_selected_ids
    if len(ids) > limit:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Trop d'enregistrements sélectionnés (max {limit}).",
        )


def enforce_export_count(count: int) -> None:
    """Reject exports that would load/generate too many records."""
    limit = settings.max_export_records
    if count > limit:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"Export limité à {limit} enregistrements.",
        )
