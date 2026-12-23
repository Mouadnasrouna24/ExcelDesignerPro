from urllib.parse import urlparse

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_PRODUCTION_PLACEHOLDERS = {
    "",
    "change-me",
    "changeme",
    "change-me-in-local-env",
    "secret",
}
_RATE_LIMIT_BACKENDS = {"auto", "memory", "redis"}
_LOG_LEVELS = {"CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"}


class Settings(BaseSettings):
    """Environment-driven application settings.

    No real secrets are hardcoded. Use `.env` locally (see `.env.example`);
    production must provide explicit secure values and pass the validation
    below.
    """

    app_name: str = "ExcelDesignerPro"
    app_env: str = "development"
    app_debug: bool = True
    app_secret_key: str = "change-me-in-local-env"

    backend_host: str = "127.0.0.1"
    backend_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # PostgreSQL (strict per-user data isolation; every business row must carry user_id)
    # Required: Alembic and the runtime engine both use this exact environment value.
    database_url: str

    # Auth (real). No fake authentication.
    jwt_secret: str = "change-me-in-local-env"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7
    auth_cookie_name: str = "edp_access"
    auth_refresh_cookie_name: str = "edp_refresh"
    csrf_cookie_name: str = "edp_csrf"
    csrf_header_name: str = "X-CSRF-Token"
    cookie_secure: bool = False  # set True behind HTTPS in production
    cookie_samesite: str = "lax"

    # Rate limiting. `auto` uses memory in development and Redis in production.
    rate_limit_backend: str = "auto"
    rate_limit_login_per_minute: int = 10
    rate_limit_register_per_minute: int = 5
    redis_url: str = "redis://localhost:6379/0"
    redis_connect_timeout_seconds: float = 0.2
    redis_socket_timeout_seconds: float = 0.2

    # Resource limits. These protect request parsing and export generation.
    max_request_body_bytes: int = 8 * 1024 * 1024
    max_upload_bytes: int = 2 * 1024 * 1024
    max_export_records: int = 1000
    max_export_selected_ids: int = 500

    # Temporary file management for streamed downloads.
    temp_dir: str = ""
    temp_file_ttl_seconds: int = 3600

    log_level: str = "INFO"

    # Deployment trust boundaries. Empty trusted_proxies means no forwarded
    # headers are trusted; list IPs/CIDRs of proxies you control.
    trusted_hosts: str = "localhost,127.0.0.1,testserver"
    trusted_proxies: str = ""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def trusted_hosts_list(self) -> list[str]:
        return [host.strip() for host in self.trusted_hosts.split(",") if host.strip()]

    @property
    def trusted_proxies_list(self) -> list[str]:
        return [proxy.strip() for proxy in self.trusted_proxies.split(",") if proxy.strip()]

    @property
    def is_production(self) -> bool:
        return self.app_env.strip().lower() == "production"

    @property
    def uses_shared_rate_limit(self) -> bool:
        return self.rate_limit_backend == "redis" or (
            self.rate_limit_backend == "auto" and self.is_production
        )

    @model_validator(mode="after")
    def validate_production_settings(self) -> "Settings":
        problems: list[str] = []

        self.rate_limit_backend = self.rate_limit_backend.strip().lower()
        self.log_level = self.log_level.strip().upper()
        self.cookie_samesite = self.cookie_samesite.strip().lower()

        if self.rate_limit_backend not in _RATE_LIMIT_BACKENDS:
            problems.append("RATE_LIMIT_BACKEND must be auto, memory, or redis")
        if self.log_level not in _LOG_LEVELS:
            problems.append("LOG_LEVEL must be CRITICAL, ERROR, WARNING, INFO, or DEBUG")

        positive_limits = {
            "MAX_REQUEST_BODY_BYTES": self.max_request_body_bytes,
            "MAX_UPLOAD_BYTES": self.max_upload_bytes,
            "MAX_EXPORT_RECORDS": self.max_export_records,
            "MAX_EXPORT_SELECTED_IDS": self.max_export_selected_ids,
            "TEMP_FILE_TTL_SECONDS": self.temp_file_ttl_seconds,
            "REDIS_CONNECT_TIMEOUT_SECONDS": self.redis_connect_timeout_seconds,
            "REDIS_SOCKET_TIMEOUT_SECONDS": self.redis_socket_timeout_seconds,
        }
        for name, value in positive_limits.items():
            if value <= 0:
                problems.append(f"{name} must be positive")
        if self.max_upload_bytes > self.max_request_body_bytes:
            problems.append("MAX_UPLOAD_BYTES must not exceed MAX_REQUEST_BODY_BYTES")

        if self.uses_shared_rate_limit and not self.redis_url.startswith(("redis://", "rediss://")):
            problems.append("REDIS_URL must be a redis:// or rediss:// URL")

        if not self.is_production:
            if problems:
                raise ValueError("Configuration invalid: " + "; ".join(problems))
            return self

        for field_name in ("app_secret_key", "jwt_secret"):
            value = getattr(self, field_name)
            if value.strip().lower() in _PRODUCTION_PLACEHOLDERS or len(value) < 32:
                problems.append(f"{field_name} must be a strong non-placeholder value")

        if self.app_debug:
            problems.append("APP_DEBUG must be false")
        if not self.cookie_secure:
            problems.append("COOKIE_SECURE must be true")
        if self.cookie_samesite not in {"lax", "strict", "none"}:
            problems.append("COOKIE_SAMESITE must be lax, strict, or none")
        if self.jwt_algorithm.lower() == "none":
            problems.append("JWT_ALGORITHM must not be none")
        if not self.database_url.startswith(("postgresql://", "postgresql+psycopg://")):
            problems.append("DATABASE_URL must be a PostgreSQL URL")
        if self.rate_limit_backend == "memory":
            problems.append("RATE_LIMIT_BACKEND must be auto or redis in production")

        loopback_hosts = {"localhost", "127.0.0.1", "::1", "testserver"}

        cors_hosts = [(urlparse(origin).hostname or "").lower() for origin in self.cors_origins_list]
        if (
            not cors_hosts
            or "*" in cors_hosts
            or any(not host or host in loopback_hosts for host in cors_hosts)
        ):
            problems.append("CORS_ORIGINS must be an explicit non-loopback allowlist")

        trusted_hosts = [host.split(":", 1)[0].strip().lower() for host in self.trusted_hosts_list]
        if (
            not trusted_hosts
            or "*" in trusted_hosts
            or any(not host or host in loopback_hosts for host in trusted_hosts)
        ):
            problems.append("TRUSTED_HOSTS must be an explicit non-loopback allowlist")
        if "*" in self.trusted_proxies_list:
            problems.append("TRUSTED_PROXIES must not be '*'")

        if problems:
            raise ValueError("Production configuration invalid: " + "; ".join(problems))
        return self


settings = Settings()
