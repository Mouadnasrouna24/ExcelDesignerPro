import secrets
from urllib.parse import urlparse

from fastapi import HTTPException, Request, Response, status

from app.core.config import settings

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def generate_csrf_token() -> str:
    return secrets.token_urlsafe(32)


def set_csrf_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=settings.csrf_cookie_name,
        value=token,
        httponly=False,  # frontend must read/send it back as header
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        max_age=settings.access_token_expire_minutes * 60,
        path="/",
    )


def clear_csrf_cookie(response: Response) -> None:
    response.delete_cookie(
        key=settings.csrf_cookie_name,
        httponly=False,
        secure=settings.cookie_secure,
        samesite=settings.cookie_samesite,
        path="/",
    )


def _origin_allowed(origin: str) -> bool:
    allowed = set(settings.cors_origins_list)
    return origin in allowed


def _validate_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if origin:
        if not _origin_allowed(origin):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="CSRF validation failed")
        return
    referer = request.headers.get("referer")
    if referer:
        parsed = urlparse(referer)
        ref_origin = f"{parsed.scheme}://{parsed.netloc}" if parsed.scheme and parsed.netloc else ""
        if not _origin_allowed(ref_origin):
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="CSRF validation failed")


def enforce_csrf(request: Request, require_token: bool = True) -> None:
    """CSRF defense for cookie-authenticated state-changing requests.

    - Validates Origin/Referer when present against allowed origins.
    - Requires matching double-submit token (cookie + X-CSRF-Token header)
      when require_token is True.
    """
    if request.method.upper() in SAFE_METHODS:
        return

    _validate_origin(request)

    if not require_token:
        return

    cookie_token = request.cookies.get(settings.csrf_cookie_name)
    header_token = request.headers.get(settings.csrf_header_name)
    if not cookie_token or not header_token or not secrets.compare_digest(cookie_token, header_token):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="CSRF validation failed")


def require_csrf(request: Request) -> None:
    enforce_csrf(request, require_token=True)


def require_origin_only(request: Request) -> None:
    enforce_csrf(request, require_token=False)
