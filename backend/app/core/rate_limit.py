import threading
import time
from collections import defaultdict, deque
from typing import Any

from fastapi import HTTPException, Request, status

from app.core.config import Settings, settings
from app.core.logging import get_logger, log_best_effort_failure
from app.core.proxy import first_valid_forwarded_ip, peer_is_trusted

logger = get_logger("rate_limit")

_TOO_MANY = "Too many requests. Please try again later."
_UNAVAILABLE = "Rate limit service unavailable. Please try again later."

# Increment atomically and set expiry only when the bucket is first created.
# Rejected hits still increment, but cannot extend the window.
_REDIS_EVAL_SCRIPT = """
local current = redis.call('INCR', KEYS[1])
if current == 1 then
  redis.call('PEXPIRE', KEYS[1], ARGV[1])
end
return current
"""


class InMemoryRateLimiter:
    """Per-process limiter. Safe default for local development only."""

    def __init__(self) -> None:
        self._hits: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def hit(self, key: str, limit: int, window_seconds: int = 60) -> None:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            q = self._hits[key]
            while q and q[0] < cutoff:
                q.popleft()
            if len(q) >= limit:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=_TOO_MANY,
                )
            q.append(now)

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


class RedisRateLimiter:
    """Shared limiter for multi-worker/multi-instance deployments.

    Redis client creation is lazy so development images do not require a Redis
    package connection at import time. Any backend failure is fail-closed: we
    never silently allow traffic when a configured shared limiter is down.
    """

    def __init__(
        self,
        url: str,
        *,
        connect_timeout: float,
        socket_timeout: float,
        key_prefix: str = "edp:rl:",
    ) -> None:
        self.url = url
        self.connect_timeout = connect_timeout
        self.socket_timeout = socket_timeout
        self.key_prefix = key_prefix
        self._client: Any | None = None

    @property
    def client(self) -> Any:
        if self._client is None:
            import redis

            self._client = redis.Redis.from_url(
                self.url,
                decode_responses=True,
                socket_connect_timeout=self.connect_timeout,
                socket_timeout=self.socket_timeout,
            )
        return self._client

    def hit(self, key: str, limit: int, window_seconds: int = 60) -> None:
        try:
            current = int(
                self.client.eval(
                    _REDIS_EVAL_SCRIPT,
                    1,
                    f"{self.key_prefix}{key}",
                    int(window_seconds * 1000),
                )
            )
        except Exception as exc:
            log_best_effort_failure(
                logger,
                "rate_limit_backend_unavailable",
                exc,
                operation="rate_limit",
                reason="eval_failed",
            )
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=_UNAVAILABLE,
            ) from None

        if current > limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=_TOO_MANY,
            )

    def reset(self) -> None:
        """Remove only this application's limiter keys (test/support utility)."""
        try:
            for key in self.client.scan_iter(match=f"{self.key_prefix}*"):
                self.client.delete(key)
        except Exception as exc:
            log_best_effort_failure(
                logger,
                "rate_limit_reset_failed",
                exc,
                operation="rate_limit",
                reason="reset_failed",
            )


def create_rate_limiter(config: Settings | None = None) -> InMemoryRateLimiter | RedisRateLimiter:
    config = config or settings
    if config.uses_shared_rate_limit:
        return RedisRateLimiter(
            config.redis_url,
            connect_timeout=config.redis_connect_timeout_seconds,
            socket_timeout=config.redis_socket_timeout_seconds,
        )
    return InMemoryRateLimiter()


rate_limiter = create_rate_limiter()


def client_ip(request: Request) -> str:
    """Resolve the rate-limit identity from a trusted proxy chain only."""
    peer = request.client.host if request.client else None

    if peer_is_trusted(peer):
        forwarded_ip = first_valid_forwarded_ip(request.headers.get("x-forwarded-for"))
        if forwarded_ip is None:
            forwarded_ip = first_valid_forwarded_ip(request.headers.get("x-real-ip"))
        if forwarded_ip is not None:
            return forwarded_ip

    return peer or "unknown"
