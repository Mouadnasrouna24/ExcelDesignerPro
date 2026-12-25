"""Single-container HEALTHCHECK probe.

Sends an allowed Host derived from TRUSTED_HOSTS through local nginx so
TrustedHostMiddleware is never bypassed or weakened. Fails closed when no
explicit trusted host is configured.
"""

import os
import urllib.request


def allowed_host() -> str:
    """Return the first explicit configured trusted host, without any :port."""
    for entry in os.environ.get("TRUSTED_HOSTS", "").split(","):
        host = entry.strip().split(":", 1)[0].strip()
        if host and host != "*":
            return host
    return ""


def main() -> int:
    host = allowed_host()
    if not host:
        return 1
    port = os.environ.get("PORT", "3000")
    url = f"http://127.0.0.1:{port}/api/health/live"
    request = urllib.request.Request(url, headers={"Host": host})
    with urllib.request.urlopen(request, timeout=3):
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
