# Phase 25 — Test & Release Certification Report

**Project:** `ExcelDesignerPro-Web/` (original `HAC78/` untouched)
**Scope:** Release-readiness verification only. No new features, no redesign, no public deploy, no secrets published.
**Verdict: READY WITH LIMITATIONS**

---

## Environment constraints (honest, not fabricated)

The following infrastructure was **unavailable** in this environment, so those items could not be executed against real systems and are marked NOT TESTED (justification given per area):

- **Docker Desktop daemon:** The `com.docker.service` is stopped and cannot start in this headless environment (no WSL2 backend, no GUI). `docker info` reports only the client. Therefore no Docker Compose stack, no Docker-based PostgreSQL, no Docker-based Redis.
- **Local PostgreSQL:** `psql`, `pg_dump`, `pg_restore`, `initdb` are not installed; port 5432 has no listener.
- **Redis:** no local Redis instance.
- **Browser test framework:** none installed in `frontend/package.json` (no Playwright/Puppeteer/Cypress); installing Playwright + Chromium would be a heavy, unverifiable infrastructure change outside Phase 25 scope.
- **TLS certificates / domain:** none present; none added.

All code-level testing below was executed with real evidence.

---

## 1. Backend test suite — PASS

Command: `.venv\Scripts\python.exe -m pytest -q` from `backend/`

**Result: 229 passed, 0 failed** (~2 min 45 s)
- 225 pre-existing tests across `test_auth`, `test_security_hardening`, `test_isolation`, `test_records_integrity`, `test_clients`, `test_custom_templates`, `test_dashboard`, `test_deployment_config`, `test_health`, `test_reliability`, `test_phase12`, `test_invoices`, `test_products`, `test_stock`, `test_reports`, `test_settings`, `test_notifications`, `test_template_version_integrity`, `test_generate`.
- 4 new Alembic migration regression tests (`test_alembic_migrations.py`, added below).

Covered with evidence: authentication (register/login/logout/me, 401 on bad/expired/tampered tokens), CSRF (double-submit cookie+header required on state-changing routes; origin/referer allowlist), session cookies (HttpOnly, Secure/SameSite configurable), trusted proxies (forwarded headers honored only for explicitly configured peers; `X-Forwarded-For` not trusted from untrusted peers), rate limiting (login/register per-IP and per-email buckets, 429 on excess), production config rejection (placeholder secrets, debug=true, cookie_secure=false, loopback `*` CORS/hosts rejected), upload/request/export limits (413 on oversized body/upload/selected-ids/record count), tenant isolation (cross-user read/modify/delete/export/activity/template all 404/excluded), record integrity (montant validation incl. NaN/Infinity, business-ID collision retry, 409 after retry exhaustion, per-user sequences), exports (user-scoped XLSX/PDF/JSON/backup), notifications, settings (remember=true durable / remember=false session overlay), template versioning.

---

## 2. Frontend build — PASS

Command: `npm run build` (`tsc -b && vite build`) from `frontend/`

**Result:** built successfully in ~3 s; `dist/` contains `index.html`, `assets/index-*.css`, `assets/index-*.js`. TypeScript typecheck (`tsc -b`) passed as part of the build. No test runner is configured for the frontend (no vitest/jest), so no frontend unit tests exist to run.

---

## 3. Alembic migrations — PASS (validated on SQLite; real PostgreSQL NOT available)

Migration chain `0001` → `0005` validated with real Alembic commands (`upgrade head`, `downgrade base`, re-`upgrade head`) against a private SQLite DB:
- Fresh install applies all 8 tables (`users`, `records`, `record_counters`, `activity_logs`, `user_settings`, `custom_templates`, `custom_template_versions`, `notifications`) + `alembic_version`.
- Full downgrade to `base` drops every business table (rollback works).
- Re-upgrade after downgrade recreates the schema (idempotent re-migration).
- Indexes present: `ix_records_user_id`, `ix_custom_template_versions_user_id`, `ix_custom_templates_user_id`, etc.
- Constraints present: `uq_template_version` on (`user_id`, `template_id`, `version_number`); FKs `fk_custom_template_versions_user_id` → `users(id)` and `fk_template_versions_user_template` → `custom_templates(user_id, template_id)`, both `ON DELETE CASCADE`.
- `notifications.is_read` default normalized.

**PostgreSQL-specific execution:** NOT TESTED (no PostgreSQL server / Docker). The migrations are written portable (SQLAlchemy `batch_alter_table`/`recreate="auto"` on SQLite, native ALTER DDL on PostgreSQL; PostgreSQL-specific `UPDATE ... FROM` backfill in `0005`). DDL, ordering, and rollback safety are verified; real-PG execution is infrastructure-gated.

### Defect found and fixed (release-blocking: rollback was broken)
The full downgrade `head → base` failed with `ValueError: No such index: 'ix_custom_template_versions_user_id'`. Migration `0005` downgrade dropped `ix_custom_template_versions_user_id`, but that index was created by `0003` and `0003`'s own downgrade also drops it → double drop.

Fix: `backend/alembic/versions/0005_tenant_safe_template_versions.py` — `0005` downgrade no longer drops `0003`'s index (0005 never creates it); `0003` downgrade removes it. Verified full `head → base` rollback now succeeds. Also corrected the pre-existing `test_alembic_downgrade_restores_pre_0005_schema` assertion, which wrongly expected the `0003`-owned index to be absent after a `0005`-only downgrade (pre-0005 schema includes `0003`'s index).

### Secondary fix (test-harness, not app behavior)
`backend/alembic/env.py` called `logging.config.fileConfig(alembic.ini)` with default `disable_existing_loggers=True`, which disabled the `app`/`app.rate_limit` loggers for the rest of the test session whenever an Alembic test ran. This broke caplog capture in the reliability logging tests (they asserted the 503 fail-closed status — which passed — but the event-name capture came back empty). Fixed: `fileConfig(..., disable_existing_loggers=False)`. The fail-closed behavior itself (HTTP 503, no secret text in `detail`) was already correct and is verified.

---

## 4. Security — PASS (suite-level); one SSRF limitation documented

Suite-verified (real assertions, all pass): auth cookies HttpOnly/Secure/SameSite; CSRF double-submit + origin/referer on all state-changing routes; trusted-proxy boundary (forwarded headers only from configured peers); rate limiting fail-closed; production-config rejection (placeholder/weak secrets, debug, insecure cookies, loopback `*` CORS/trusted hosts); per-user tenant isolation; request/upload/export limits.

**SSRF finding (documented limitation, not code-blocking):** The `ai_url` settings validator (`app/schemas/settings.py:_validate_ai_url`) accepts any `http(s)` URL with a host, including loopback (`127.0.0.1`, `localhost`) and link-local/private addresses (e.g. `169.254.169.254` cloud metadata). An authenticated user could cause the server to fetch internal URLs via Ollama planning. Exploit requires an authenticated user and is limited to outbound server-side requests. The default `ai_url` is `http://localhost:11434` (local Ollama), so blanket loopback blocking would break the intended local-dev workflow. **Recommendation for production:** add private/link-local/loopback IP-literal rejection for user-supplied `ai_url` and/or restrict outbound egress from the backend container. No code change made here to avoid breaking the documented localhost-Ollama default.

Redis failover behavior (fail-closed 503 when Redis is down) is code-reviewed and unit-tested with a fake Redis client; real-Redis failover NOT TESTED (no Redis server).

---

## 5. Integration / browser testing — NOT TESTED

No end-to-end browser test framework is installed (`frontend/package.json` has no Playwright/Puppeteer/Cypress/vitest). Running browser E2E would require a live backend + frontend + proxy stack plus a browser, none of which can be stood up here (no Docker, no browser test runner). No browser-console or network-error checks were performed. **Not fabricated.** Recommend adding Playwright E2E (registration, login, dashboard, CRUD, templates, generation, exports, notifications, settings, responsive layouts) against a real Compose stack as a follow-up once Docker is available.

---

## 6. Backup and recovery — NOT TESTED (no PostgreSQL server)

`pg_dump`/`pg_restore` against a disposable PostgreSQL database could not be performed (no PostgreSQL installed, no Docker to run `postgres:16`).

Documented procedure (from README, untested):
- Back up the `postgres_data` Compose volume before upgrades/destructive ops (e.g. `docker run --rm -v edp_postgres_data:/source -v $(pwd):/dest alpine tar czf /dest/backup.tar.gz -C /source .`), or use `pg_dump` against a running Postgres.
- Restore: recreate DB, `pg_restore` into a fresh/disposable database, verify `alembic current` is at head and the app health `/api/health/ready` passes.
- `docker compose down -v` is DESTRUCTIVE (deletes the PostgreSQL volume); never run without a backup.
- Backup frequency/retention and recovery limitations are deployment-specific and not defined in this repository; no automated backup scheduler is shipped.

---

## 7. Deployment verification — NOT TESTED (Docker daemon unavailable)

Could not build Docker images or start the Compose stack (`docker compose up -d --build`). Therefore not verified: PostgreSQL/Redis/backend/frontend/proxy containers, health endpoints (`/api/health/live`, `/api/health/ready`, `/api/health`, `/healthz`), nginx same-origin proxy, or HTTPS with real certificates/domain. The Compose file and nginx configs are present and reviewed; `nginx.prod.conf` is an HTTPS-ready template (no certs included, per README). Real HTTPS deployment remains unconfigured and untested.

Per README rules: HTTPS/production is not claimed operational unless configured, started, and tested with real infrastructure. It has not been.

---

## Regression tests added

- `backend/tests/test_alembic_migrations.py` — 4 tests: fresh `upgrade head`, full `downgrade base` rollback, re-upgrade after downgrade, tenant-safe constraints/indexes/FKs. Uses a private temp DB so it does not collide with the conftest-managed test DB.

## Files changed

- `backend/alembic/versions/0005_tenant_safe_template_versions.py` — fixed downgrade double-index-drop (rollback safety).
- `backend/alembic/env.py` — `fileConfig(disable_existing_loggers=False)` so Alembic doesn't disable app loggers.
- `backend/tests/test_alembic_migrations.py` — new migration regression tests.
- `backend/tests/test_template_version_integrity.py` — corrected a pre-existing assertion about the `0003`-owned index after a `0005`-only downgrade.

No changes to `HAC78/`, no new features, no redesign, no `.env` or secrets committed.

---

## Readiness verdict

**READY WITH LIMITATIONS**

Basis: the application code passes its full backend suite (229/229) and frontend build, Alembic upgrade/downgrade/rollback is verified, and authentication/CSRF/tenant-isolation/rate-limiting/limits/security-config behaviors are all asserted and passing. Two confirmed defects (broken migration rollback; Alembic `fileConfig` disabling app loggers) were fixed and covered with regression tests.

Limitations (evidence-gated, not code defects):
- Real PostgreSQL migration/runtime testing not performed (no server/Docker).
- Docker Compose runtime and health endpoints not exercised (Docker daemon unavailable).
- Real Redis failover, HTTPS/TLS with real certs/domain, and browser E2E not performed (no infrastructure/framework).
- `ai_url` SSRF validation accepts loopback/private/link-local hosts; production egress hardening recommended.

Do not deploy publicly or publish secrets. Before any production deploy, complete the NOT TESTED items above against real infrastructure (PostgreSQL 16, Redis, Docker Compose, real TLS certs, browser E2E) and add private-IP rejection for `ai_url` if outbound egress cannot be restricted.
