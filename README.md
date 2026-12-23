# ExcelDesignerPro-Web

This folder is the **new** web version workspace for **ExcelDesignerPro**. The original desktop project in `../HAC78/` is **untouched** and remains the source of truth.

## Current status
- Full-stack web application: React + TypeScript + Vite frontend, FastAPI/SQLAlchemy backend, PostgreSQL-oriented schema with strict per-user isolation.
- Original Python Excel/PDF generation engine vendored in `backend/app/engine/` (code only; no user data copied).
- Alembic migrations, real auth/cookies/CSRF, records/templates/settings/notifications, Excel/PDF generation and exports are implemented.
- Phase 23 adds Docker Compose, an HTTPS-ready same-origin nginx proxy, host/proxy trust boundaries, and separate liveness/readiness endpoints.
- Earlier phase notes are retained below for fidelity context; deployment instructions are authoritative in the Phase 23 section.

## Structure
```text
ExcelDesignerPro-Web/
  .env.example
  .gitignore
  README.md
  docker-compose.yml         # backend + PostgreSQL + nginx proxy
  frontend/                  # React + TypeScript + Vite + nginx configs
    Dockerfile
    nginx.conf               # default HTTP same-origin proxy
    nginx.prod.conf          # HTTPS-ready template
    src/
  backend/
    Dockerfile
    requirements.txt
    alembic/                 # migrations
    app/
      main.py                # FastAPI app + CORS + trusted hosts/proxies
      core/config.py         # env config + production validation
      core/db.py             # SQLAlchemy engine/session base
      api/                   # route modules (auth, records, exports, ...)
      models/                # per-user scoped models
      schemas/
      services/
      engine/                # vendored original generation engine (code only)
```

## Prerequisites
- Docker Engine 24+ with Compose v2 (`docker compose version`) for the containerized path.
- Node.js 20+ and npm for frontend development/builds.
- Python 3.11+ and PostgreSQL 15+ for running services directly without Docker.
- A real TLS certificate and private key for any HTTPS deployment. None are included here.

## Important rules
- Original `HAC78/` is never modified.
- No sensitive/personal data or real databases are copied into this project.
- All business data is scoped by `user_id` (strict per-user isolation).
- Authentication, CSRF protection, and tenant isolation must not be bypassed.
- Never commit `.env`; `.gitignore` excludes `.env` and `.env.*` except `.env.example`.
- Do not claim HTTPS or production deployment is operational unless it has actually been configured, started, and tested with real infrastructure.

## Phase 23 — Deployment and runtime hardening

### Environment variables

Copy the example file and fill in local values:

```powershell
Copy-Item .env.example .env
```

`.env.example` contains placeholders only and is safe to commit. Do not commit the resulting `.env`.

Variables required by `docker compose up` (Compose fails fast if missing):

| Variable | Purpose |
| --- | --- |
| `POSTGRES_PASSWORD` | Password for the `db` service; also embedded into `DATABASE_URL` for the backend. |
| `APP_SECRET_KEY` | Application secret; must be non-placeholder and at least 32 characters when `APP_ENV=production`. |
| `JWT_SECRET` | Signing secret; must be non-placeholder and at least 32 characters when `APP_ENV=production`. |
| `CORS_ORIGINS` | Explicit origin allowlist; `*` is rejected in production. |
| `TRUSTED_HOSTS` | Explicit comma-separated `Host` header allowlist; `*` is rejected in production. |

Other important variables:

| Variable | Default in Compose | Notes |
| --- | --- | --- |
| `APP_ENV` | `production` | Production enables fail-fast config validation. Use `development` only for local source runs. |
| `APP_DEBUG` | `false` | Must be `false` in production. |
| `COOKIE_SECURE` | `true` | Required in production; needs HTTPS between browser and proxy. |
| `COOKIE_SAMESITE` | `lax` | `lax`, `strict`, or `none`. |
| `DATABASE_URL` | Derived from `POSTGRES_*` | Required when running the backend outside Compose. Compose builds it from `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_DB`. |
| `TRUSTED_PROXIES` | `172.28.0.0/16` | Only these peer IPs/CIDRs may set `X-Forwarded-*`. Empty means trust none. Do not set `*`. |
| `VITE_API_BASE_URL` | `/api` | Same-origin default. Override only for split-origin deployments. |
| `VITE_DEV_API_TARGET` | `http://127.0.0.1:8000` | Used only by the Vite dev server's `/api` proxy. |
| `HTTP_PORT` | `8080` | Host port mapped to nginx port 80. |
| `HTTPS_PORT` | `8443` | Host port mapped to nginx port 443 when using the TLS config. |
| `NGINX_CONF` | `./frontend/nginx.conf` | Relative path of the nginx config mounted into the proxy. |
| `TLS_CERT_DIR` | `./frontend/certs` | Directory containing `fullchain.pem` and `privkey.pem`. |
| `WEB_CONCURRENCY` | `2` | Uvicorn worker count in the backend container. |

The nginx config forwards `X-Forwarded-For` as `$remote_addr` rather than appending client-supplied values. The backend also ignores forwarded headers unless the direct peer is in `TRUSTED_PROXIES`.

### Local Docker startup

From the `ExcelDesignerPro-Web/` directory:

```powershell
docker compose config
docker compose up -d --build
docker compose ps
```

Open `http://localhost:8080`. nginx serves the SPA and proxies `/api` to the backend on the same origin, so browser cookies stay first-party.

Health endpoints:

- `http://localhost:8080/api/health/live` — process liveness, no database access.
- `http://localhost:8080/api/health/ready` — database readiness; returns HTTP 503 when `SELECT 1` fails.
- `http://localhost:8080/api/health` — backward-compatible liveness alias.
- `http://localhost:8080/healthz` — nginx itself.

### Database migrations

The backend image runs `alembic upgrade head` before starting Uvicorn. The `db` healthcheck must pass before the backend starts.

Manual migration check or execution:

```powershell
docker compose exec backend alembic current
docker compose exec backend alembic upgrade head
```

Do not downgrade a production database without a backup and a reviewed recovery plan. The Phase 22 migration `0005_tenant_safe_template_versions` intentionally fails on ambiguous legacy ownership rather than deleting or reassigning user data.

### Production deployment and TLS

This repository provides an HTTPS-ready nginx template, not a completed HTTPS deployment. To deploy with real TLS:

1. Obtain a certificate and private key for your actual domain (for example from Let's Encrypt). Do not add them to the repository.
2. Place them on the Docker host, for example as `frontend/certs/fullchain.pem` and `frontend/certs/privkey.pem`, with permissions readable by the nginx container.
3. In `.env`, set at minimum:
   ```dotenv
   APP_ENV=production
   APP_DEBUG=false
   COOKIE_SECURE=true
   HTTP_PORT=80
   HTTPS_PORT=443
   NGINX_CONF=./frontend/nginx.prod.conf
   TLS_CERT_DIR=./frontend/certs
   CORS_ORIGINS=https://your-domain.example
   TRUSTED_HOSTS=your-domain.example
   TRUSTED_PROXIES=172.28.0.0/16
   ```
   Replace `your-domain.example` and all placeholder secrets with real values. Keep `TRUSTED_PROXIES` limited to the network(s) you control; adjust it if you change the Compose subnet.
4. Start or recreate the proxy:
   ```powershell
   docker compose up -d --build
   docker compose ps
   ```
5. Verify from outside the host:
   ```powershell
   curl -i https://your-domain.example/api/health/live
   curl -i https://your-domain.example/api/health/ready
   ```
   Also confirm in a browser that the session cookie is `Secure`, the SPA loads over HTTPS, and an authenticated same-origin `/api` request succeeds.

`frontend/nginx.prod.conf` redirects HTTP to HTTPS, enables TLS 1.2/1.3 and HSTS, serves the SPA, and proxies `/api` to the backend. HSTS is only appropriate once HTTPS is known to work for the domain. For certificate renewal, replace the mounted files and reload/recreate the proxy container.

If your production infrastructure terminates TLS at an external load balancer instead, keep `nginx.conf`, ensure the load balancer forwards to nginx, set `TRUSTED_PROXIES` to the load balancer's real peer CIDR, and make sure nginx preserves exactly one trustworthy forwarded-client value. Do not trust arbitrary `X-Forwarded-For` values.

### Shutdown and data safety

```powershell
docker compose stop          # pause services without removing containers
docker compose start         # resume them
docker compose down          # remove containers/network; postgres_data volume is preserved
docker compose down -v       # DESTRUCTIVE: also deletes the PostgreSQL volume
```

Back up the `postgres_data` volume before upgrades or destructive operations.

### Local source-mode development (without Docker)

```powershell
Copy-Item .env.example .env
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

In a second terminal:

```powershell
cd frontend
npm install
npm run dev
```

With `VITE_API_BASE_URL=/api`, the Vite dev server proxies `/api` to `VITE_DEV_API_TARGET` (default `http://127.0.0.1:8000`). Open `http://localhost:5173`. Direct backend health checks are available at `http://127.0.0.1:8000/api/health/live` and `/api/health/ready`.

### Verification commands used for this phase

From `backend/`:

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_health.py tests/test_deployment_config.py
.\.venv\Scripts\python.exe -m pytest -q
```

From `frontend/`:

```powershell
npm run build
```

Config validation tests use dummy non-deployed secrets. No real credentials or certificates are present in this repository.

## Phase 24 — Reliability and abuse protection

### Shared rate limiting

`RATE_LIMIT_BACKEND` controls the limiter used by the auth endpoints:

| Value | Behavior |
| --- | --- |
| `auto` | In-memory limiter in development; Redis limiter in production. |
| `memory` | In-process limiter only. Rejected when `APP_ENV=production`. |
| `redis` | Shared Redis limiter in any environment. |

Additional variables:

| Variable | Default | Notes |
| --- | --- | --- |
| `REDIS_URL` | `redis://redis:6379/0` | Use `rediss://...` for TLS. Compose provides a Redis service at this hostname. |
| `REDIS_CONNECT_TIMEOUT_SECONDS` | `0.2` | Connection timeout. |
| `REDIS_SOCKET_TIMEOUT_SECONDS` | `0.2` | Read/write timeout. |
| `RATE_LIMIT_LOGIN_PER_MINUTE` | `10` | Applies to both IP and email buckets on login. |
| `RATE_LIMIT_REGISTER_PER_MINUTE` | `5` | Applies per client IP on registration. |

Redis is the limiter store in production. A Redis failure is **fail-closed**: rate-limited requests receive HTTP 503 instead of being allowed through. The in-memory limiter remains a safe development fallback. Client identity still comes only from the trusted-proxy logic in Phase 23; arbitrary `X-Forwarded-For` values are not trusted.

`docker-compose.yml` includes a `redis:7-alpine` service with a healthcheck, and the backend waits for it before starting. You may point `REDIS_URL` at an external/managed Redis instance instead.

### Request, upload, and export limits

| Variable | Default | Purpose |
| --- | --- | --- |
| `MAX_REQUEST_BODY_BYTES` | `8388608` (8 MiB) | Hard cap on total request body size, enforced from `Content-Length` and by counting streamed bytes. |
| `MAX_UPLOAD_BYTES` | `2097152` (2 MiB) | Cap for uploaded custom-template JSON files. Must not exceed `MAX_REQUEST_BODY_BYTES`. |
| `MAX_EXPORT_RECORDS` | `1000` | Maximum records loaded into Excel/PDF/JSON exports or record-based generation. |
| `MAX_EXPORT_SELECTED_IDS` | `500` | Maximum number of IDs accepted in a selected-record export. |

Exceeding a limit returns a clear HTTP 413 with a JSON `detail`. All user-scoped export/generation queries keep their existing `user_id` filters and ownership checks; limits are applied before building large `IN (...)` clauses or loading rows.

Keep nginx `client_max_body_size` aligned with `MAX_REQUEST_BODY_BYTES`. The shipped configs use `8m`.

### Temporary files and streaming cleanup

Generated XLSX/PDF downloads are written to managed temp files and then streamed in 64 KiB chunks instead of being read fully into memory. The file is deleted when the response finishes or fails.

Other variables:

| Variable | Default | Notes |
| --- | --- | --- |
| `TEMP_DIR` | system temp dir | Directory for `edp_export_*` files. It is created automatically if configured. |
| `TEMP_FILE_TTL_SECONDS` | `3600` | Before each new export, stale application-owned temp files older than this are swept. Unrelated files are never touched. |
| `LOG_LEVEL` | `INFO` | Structured JSON log level for the `app` logger. |

Mount a writable, monitored volume if you override `TEMP_DIR` in a container. Ensure sufficient disk space for concurrent exports.

### Operational reliability

Silent `except Exception: pass` handlers in notification, activity, export, generation, health-readiness, and AI fallback paths were replaced with structured logging of a static event name plus exception *type* only. Exception strings, request bodies, passwords, tokens, secrets, and user identifiers are never emitted by these handlers. Optional notification/activity failures cannot break a successful business operation.

### Phase 24 verification commands

From `backend/`:

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_reliability.py tests/test_health.py tests/test_deployment_config.py tests/test_security_hardening.py
.\.venv\Scripts\python.exe -m pytest -q
```

From `frontend/`:

```powershell
npm run build
```

These tests use fake Redis clients and never require a live Redis or PostgreSQL service. Real Redis failover behavior, managed-TLS Redis, PostgreSQL performance under large exports, and container runtime behavior still require testing with actual infrastructure.

## Phase 14.1 — Settings fidelity notes

Verified against the original `../HAC78/exceldesigner_gui.py` (read-only):

- **remember = true**: the desktop writes its whole in-memory settings dict to
  `gui_config.json`. The web API writes the effective settings to the
  authenticated user's durable `user_settings` row.
- **remember = false**: the desktop keeps applying changes in memory but skips
  the file write. The web API keeps them in a per-login session overlay:
  generation, AI status and settings reads use them immediately, but they are
  never written to the database. Re-enabling `remember` persists the whole
  in-session state, as the desktop does when saving again. A new login starts
  from the last durable values.
- **auto_open**: the desktop calls `os.startfile` / `open` / `xdg-open` on the
  generated file. Browsers cannot silently launch Excel or PDF applications.
  When `auto_open` is enabled the web UI therefore starts the file download
  automatically; the user must open the downloaded file manually. This is an
  unavoidable browser restriction — no claim of automatic application opening
  is made. With `auto_open` disabled, files are only downloaded on demand.
- **AI / Ollama**: `/api/generate/ai` resolves `ai_url` and `ai_model` from the
  authenticated user's effective settings (including the session overlay).
  Invalid URLs are rejected on update; unreachable Ollama instances fall back
  to the original local planner. Settings are strictly per user.
- **last_mode**: only the desktop's page keys are accepted; unknown values are
  rejected on update and legacy/corrupt stored values fall back to `home` on
  read. Each user's last page is restored from their own settings after login.
