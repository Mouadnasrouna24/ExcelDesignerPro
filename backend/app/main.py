from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import settings
from app.core.host_diagnostics import DiagnosticTrustedHostMiddleware, log_effective_trusted_hosts
from app.core.limits import RequestBodyLimitMiddleware
from app.core.logging import configure_logging
from app.core.proxy import TrustedProxyMiddleware

configure_logging()


def create_app() -> FastAPI:
    log_effective_trusted_hosts(settings.trusted_hosts_list)
    app = FastAPI(title=settings.app_name, debug=settings.app_debug)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", settings.csrf_header_name],
    )

    # Only the explicitly configured proxy peers may set forwarded headers.
    # With an empty TRUSTED_PROXIES list, X-Forwarded-* headers are ignored.
    app.add_middleware(TrustedProxyMiddleware, trusted_hosts=settings.trusted_proxies_list)
    app.add_middleware(DiagnosticTrustedHostMiddleware, allowed_hosts=settings.trusted_hosts_list)
    app.add_middleware(RequestBodyLimitMiddleware, max_bytes=settings.max_request_body_bytes)

    app.include_router(api_router, prefix="/api")
    return app


app = create_app()
