"""Focused checks for the single-container Deplexo deployment artifacts."""

import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOCKERFILE = ROOT / "Dockerfile"
DOCKERIGNORE = ROOT / ".dockerignore"
NGINX_TEMPLATE = ROOT / "deploy" / "nginx.conf.template"
ENTRYPOINT = ROOT / "deploy" / "entrypoint.sh"
HEALTHCHECK = ROOT / "deploy" / "healthcheck.py"


def test_root_dockerfile_builds_frontend_and_backend():
    text = DOCKERFILE.read_text(encoding="utf-8")
    assert "FROM node:20-alpine AS frontend-build" in text
    assert "COPY frontend/package.json frontend/package-lock.json ./" in text
    assert "RUN npm ci" in text
    assert "ARG VITE_API_BASE_URL=/api" in text
    assert "RUN npm run build" in text
    assert "COPY --from=frontend-build /app/frontend/dist /usr/share/nginx/html" in text
    assert "COPY backend/requirements.txt /app/backend/requirements.txt" in text
    assert "pip install --no-cache-dir -r /app/backend/requirements.txt" in text
    assert "apt-get install -y --no-install-recommends nginx libpq5" in text
    assert "USER appuser" in text
    assert 'CMD ["sh", "/app/deploy/entrypoint.sh"]' in text
    assert "EXPOSE 3000" in text
    assert "COPY deploy/healthcheck.py /app/deploy/healthcheck.py" in text
    assert 'HEALTHCHECK --interval=15s --timeout=5s --start-period=30s --retries=5 \\\n    CMD ["python", "/app/deploy/healthcheck.py"]' in text


def test_dockerfile_contains_no_secrets():
    text = DOCKERFILE.read_text(encoding="utf-8")
    args = [line.strip() for line in text.splitlines() if line.strip().startswith("ARG ")]
    assert args == ["ARG VITE_API_BASE_URL=/api"]
    for forbidden in ("PASSWORD=", "SECRET_KEY=", "JWT_SECRET=", "PRIVATE KEY"):
        assert forbidden not in text.upper()


def test_nginx_template_serves_spa_and_proxies_api():
    text = NGINX_TEMPLATE.read_text(encoding="utf-8")
    assert "listen __PORT__;" in text
    assert "root /usr/share/nginx/html;" in text
    assert "location /api/" in text
    assert "proxy_pass http://127.0.0.1:__UPSTREAM_PORT__;" in text
    assert "proxy_set_header Host $host;" in text
    assert "proxy_set_header X-Forwarded-For $remote_addr;" in text
    assert "proxy_set_header X-Forwarded-Proto $scheme;" in text
    assert "try_files $uri $uri/ /index.html;" in text
    assert "location = /healthz" in text
    # Read-only root filesystem compatibility (no writes to /var)
    assert "pid /tmp/edp-nginx.pid;" in text
    assert "client_body_temp_path /tmp/nginx/client_temp;" in text
    assert "access_log /dev/stdout" in text
    assert "error_log /dev/stderr" in text
    assert "/var/cache/nginx" not in text


def test_entrypoint_handles_port_and_process_lifecycle():
    text = ENTRYPOINT.read_text(encoding="utf-8")
    assert 'PORT="${PORT:-3000}"' in text
    assert "UPSTREAM_PORT=8001" in text
    assert 'if [ "$PORT" = "$UPSTREAM_PORT" ]; then' in text
    assert "sed -e" in text
    assert "alembic upgrade head" in text
    assert "nginx -c /tmp/edp-nginx.conf" in text
    assert 'uvicorn app.main:app --host 127.0.0.1 --port "$UPSTREAM_PORT"' in text
    assert 'trap \'shutdown; exit 0\' TERM INT HUP' in text
    assert "kill -TERM" in text
    assert "wait" in text
    assert "printenv" not in text
    assert "environ" not in text


def test_entrypoint_creates_runtime_directories_before_nginx():
    text = ENTRYPOINT.read_text(encoding="utf-8")
    mkdir_line = "mkdir -p /tmp/nginx /tmp/edp_exports"
    assert mkdir_line in text
    assert text.index(mkdir_line) < text.index("sed -e")
    assert text.index(mkdir_line) < text.index("nginx -c /tmp/edp-nginx.conf")


def test_healthcheck_sends_allowed_host_and_fails_closed():
    script = HEALTHCHECK.read_text(encoding="utf-8")
    assert "TRUSTED_HOSTS" in script
    assert 'headers={"Host": host}' in script
    assert "/api/health/live" in script
    assert 'host != "*"' in script

    seen_hosts: list[str | None] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            seen_hosts.append(self.headers.get("Host"))
            status = 200 if self.path == "/api/health/live" else 404
            self.send_response(status)
            self.end_headers()
            self.wfile.write(b'{"status":"ok"}')

        def log_message(self, *args):
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        env = dict(os.environ)
        env["PORT"] = str(server.server_address[1])

        env["TRUSTED_HOSTS"] = "  review.example.com:443 , other.example.com"
        result = subprocess.run(
            [sys.executable, str(HEALTHCHECK)], env=env, capture_output=True, text=True, timeout=10
        )
        assert result.returncode == 0, result.stderr
        assert seen_hosts == ["review.example.com"]

        env["TRUSTED_HOSTS"] = "*, review.example.com"
        result = subprocess.run(
            [sys.executable, str(HEALTHCHECK)], env=env, capture_output=True, text=True, timeout=10
        )
        assert result.returncode == 0, result.stderr
        assert seen_hosts[-1] == "review.example.com"

        count_before = len(seen_hosts)
        for trusted_hosts in ("", "*"):
            env["TRUSTED_HOSTS"] = trusted_hosts
            result = subprocess.run(
                [sys.executable, str(HEALTHCHECK)], env=env, capture_output=True, text=True, timeout=10
            )
            assert result.returncode == 1
        assert len(seen_hosts) == count_before

        env.pop("TRUSTED_HOSTS", None)
        result = subprocess.run(
            [sys.executable, str(HEALTHCHECK)], env=env, capture_output=True, text=True, timeout=10
        )
        assert result.returncode == 1
        assert len(seen_hosts) == count_before
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_dockerignore_excludes_secrets_and_local_artifacts():
    text = DOCKERIGNORE.read_text(encoding="utf-8")
    for entry in (
        ".env",
        "*.pem",
        "*.key",
        "*.crt",
        "**/.venv/",
        "**/node_modules/",
        "frontend/dist/",
        "frontend/certs/",
    ):
        assert entry in text


def test_existing_compose_deployment_is_preserved():
    assert (ROOT / "docker-compose.yml").is_file()
    compose = (ROOT / "docker-compose.yml").read_text(encoding="utf-8")
    assert "context: ./backend" in compose
    assert "context: ./frontend" in compose
    assert (ROOT / "backend" / "Dockerfile").is_file()
    assert (ROOT / "frontend" / "Dockerfile").is_file()
