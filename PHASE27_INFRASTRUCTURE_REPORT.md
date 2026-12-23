# PHASE 27 - Infrastructure Verification (Minimal, Redacted)

**Scope:** `ExcelDesignerPro-Web/` only (original project untouched; no application code changes).  
**Date:** 2026-12-23  
**Mode:** Read-only verification. No tools/dependencies installed, no data modified, no public deployment.  
**Note:** Internal network addresses, container names, database names, local paths, and operational identifiers are redacted; PASS/FAIL/NOT TESTED results are preserved.

## 1) Existing setup inspected (no repeat of prior tests)

- Reviewed: prior certification/SSRF reports, Compose manifest, env example, env file (present; contents not disclosed), proxy configs, migration chain, backend/frontend manifests.
- Prior reports already cover full backend suite / frontend build / security regressions. Those tests were **not** re-run.

## 2) Tool/service availability

| Component | Availability | Evidence |
|---|---|---|
| Docker CLI / Compose | **Available (daemon initially unavailable)** | CLI/Compose present; initial daemon query failed (engine not running). |
| PostgreSQL (host tools) | **Not available (initial)** | `psql`/`pg_dump`/`pg_restore` absent on PATH initially; no local DB listener initially. |
| Redis (host tools/service) | **Not available (initial)** | `redis-cli` absent on PATH initially; no local Redis listener initially. |
| Python / backend venv | **Available** | Project virtualenv present with `psycopg` and `redis` packages. |
| Node/npm | **Available** | Node/npm/npx present. |
| Browser test tools | **Not available** | No browser test runner declared in project; no running endpoints initially. |

## 3) Initial infrastructure checks

| Check | Result | Brief evidence |
|---|---|---|
| Docker Compose build/start | **NOT TESTED** | Docker daemon not running initially. Compose file defines DB, cache, backend, and proxy with healthchecks/depends_on. |
| Docker service health | **NOT TESTED** | No containers running initially. |
| PostgreSQL migrations (real DB) | **NOT TESTED** | No PostgreSQL service/tooling available initially. |
| Basic persistence (real DB) | **NOT TESTED** | Depends on running PostgreSQL; not available initially. |
| Migration chain static integrity (offline SQL render, non-DB) | **PASS (static only)** | Offline Alembic SQL render completed through the final revision and ended with `COMMIT` (using a dummy local URL, no DB connection). Not a real migration/persistence test. |
| Real Redis rate limiting | **NOT TESTED** | No Redis service running initially; cannot exercise real rate-limit backend. |
| Nginx frontend/API connectivity | **NOT TESTED** | Services not running initially; proxy config reviewed (SPA serving, `/api/` proxy, `/healthz`, HTTPS template). |
| Backup/restore | **NOT TESTED** | Host DB tools unavailable initially; no running PostgreSQL. |

## 4) Initial summary

- **PASS:** 1 (static migration-chain SQL render only).
- **FAIL:** 0.
- **NOT TESTED:** 7 (all real runtime infrastructure checks blocked by unavailable daemon/services/tools).

**Blocker:** Docker engine was installed but not running initially; no local DB/cache services or host DB CLI tools. Runtime checks required the environment to be started.

**No application code changed. No data modified. No public deployment.**

## 5) Real runtime smoke test follow-up (same day)

**Precondition:** Docker engine became available on re-check.

**Action taken:** Compose build/start (no volume/data deletion, no config/code changes).

| Check | Result | Brief evidence |
|---|---|---|
| Docker Compose build/start | **FAIL (backend/proxy not healthy/started)** | Images built; cache and DB started healthy; backend entered a crash loop; proxy stayed Created because it depends on a healthy backend. |
| Database service health | **PASS** | Service healthy; readiness probe accepted connections. |
| Cache service health | **PASS** | Service healthy; ping responded `PONG`. |
| Backend readiness/liveness | **FAIL** | Backend crash-looped during startup migration before serving API; liveness probe could not succeed. |
| Nginx/frontend/API connectivity | **NOT TESTED (blocked)** | Proxy not started (dependency on healthy backend); no published proxy listener from the stack. |
| Real database persistence (basic) | **PASS (isolated transactional smoke)** | Temporary-table `INSERT`/`SELECT` inside a transaction succeeded and was rolled back. No existing data modified/deleted. |
| Real cache rate-limit primitives | **PASS (primitive smoke)** | Scoped test key `INCR`/`EXPIRE`/`TTL` behaved as expected; test key deleted after check. Real app endpoint not exercised while backend was down. |
| Backup/restore | **NOT TESTED** | Host DB tools unavailable; runtime smoke limited to running services. |

**Blocking finding (evidence):** startup migration failed with `StringDataRightTruncation: value too long for type character varying(32)` because the final Alembic revision identifier exceeded the version column width. Migration transaction rolled back; no schema applied. This prevented backend startup and blocked proxy/API connectivity. No fix applied during this check.

**Data safety:** no destructive Compose teardown, no volume deletion, no DB data deletion/modification; only a rolled-back temp-table transaction and a scoped cache test key (created and deleted).

## 6) Alembic revision-ID hotfix (minimal) + migration retry

**Issue:** Final migration `revision` identifier exceeded `VARCHAR(32)` in the Alembic version table (`StringDataRightTruncation`).

**Fix (minimal, no schema/op/data change):** shortened only the `revision` string in the final migration file to <=32 chars, matching its filename/docstring. No other references existed.

| Check | Result | Brief evidence |
|---|---|---|
| Alembic revision-chain validation | **PASS** | Single head reported; linear history across all revisions. |
| Focused migration tests | **PASS** | Focused migration test module: `4 passed`. |
| Real Docker/PostgreSQL migration retry | **PASS** | Backend rebuilt/restarted only (no destructive teardown); backend became healthy; version table reported the shortened final revision. |
| Post-fix Nginx/API connectivity (real) | **PASS** | Proxy started after backend became healthy; `/healthz` and `/api/health/live` returned `200`. |

**Notes:** DB schema had been empty due to the earlier rolled-back migration; this retry applied migrations cleanly on the existing DB volume. No migration operations/schema/data logic changed. No volumes deleted.

## 7) Final minimal real application smoke test

Used the running Compose stack through the proxy; no rebuild/restart, no code/config changes, no packages installed, no unit tests or frontend build repeated. Disposable users/emails only; no passwords or tokens recorded.

| Check | Result | Brief evidence |
|---|---|---|
| 1. Register + login (disposable user 1) | **PASS** | Register `201`, login `200`. |
| 2. Dashboard access | **PASS** | Dashboard `200` with expected summary keys. |
| 3. Client CRUD (create/read/update/delete) | **PASS** | Create/read/update/delete of one temporary record: `201/200/200/200`. |
| 4. Excel + PDF export | **PASS** | Excel export `200` (valid xlsx content type, 5853 bytes); PDF export `200` (`application/pdf`, 2467 bytes); temp record deleted after. |
| 5. Template listing + Excel generation | **PASS** | Template listing `200` (157 templates); Excel generation `200` (valid xlsx content type, 6005 bytes). |
| 6. User isolation (disposable user 2) | **PASS** | Register `201`, login `200`; user 2 listed 0 records, no user-1 data leaked. |
| 7. Cleanup of test users/records | **PASS** | Only disposable test users/records deleted; remaining users/records = 0. Existing data/volumes untouched. |

**Client-side setup corrections (not application defects):** first script attempt used a reserved test email domain (`422`) and plural entity path (`400`/`404`). After correcting the temporary script to a regular test domain and singular entity path, all 14 checks passed (`PASS=14 FAIL=0`). No application code/config changed.

## 8) Phase 29 - PostgreSQL backup & restore verification (minimal)

**Setup reviewed:** project docs cover volume/data safety (preserve data volume; destructive teardown warning; back up before upgrades/destructive operations). Application JSON backup endpoint is a per-user data export, not a full database backup. No dedicated dump/restore script or doc existed.

**Method:** used the database container's native dump/restore tools, dumped the live database to a temporary custom-format file, created an isolated temporary database, restored into it only, compared against source, then removed only the temp database and temp dump file. Live database was never restored over; no service rebuilt/restarted; no volumes touched.

| Check | Result | Brief evidence |
|---|---|---|
| Real database backup | **PASS** | Custom-format dump succeeded (30559 bytes). |
| Isolated restore | **PASS** | Restore into isolated temp database succeeded. |
| Restored schema vs source | **PASS** | Both DBs: 9 identical base tables. |
| Restored Alembic revision | **PASS** | Both source and restored: same final revision. |
| Restored users/record counts | **PASS** | Both source and restored: `users=0`, `records=0`. |
| Cleanup | **PASS** | Temp database and temp dump file removed; no temp DBs remain; live database unchanged. |

**Limitation:** source DB was empty (0 users/records after smoke-test cleanup), so verification covered schema/revision/counts rather than populated row equality. No credentials or personal data exposed.

## 9) Phase 30 - HTTPS & Production Security Audit (read-only)

**Method:** inspected proxy configs, certificate directory, running proxy config, backend settings/startup/middleware/CSRF/auth code, env file (status only; values redacted), and container runtime env; made read-only HTTP/HTTPS requests. Nothing modified, rebuilt, restarted, or installed. No secrets/passwords printed.

### Layer status

| Area | Status | Evidence / distinction |
|---|---|---|
| 1. Nginx HTTPS config | **CONFIGURED (template only), NOT ACTIVE** | Prod template defines TLS 1.2/1.3, cert paths, HSTS/security headers, and HTTP-to-HTTPS 301. Active config is HTTP-only; real HTTPS handshake failed, so HTTPS is **NOT runtime-verified**. |
| 2. SSL certificates / HTTPS active | **FAIL (no certs; HTTPS not active)** | Certificate directory empty (no cert/key files). No valid HTTPS request possible. |
| 3. Secure / HttpOnly / SameSite cookies | **CONFIGURED (code), NOT PRODUCTION-ENFORCED (runtime dev)** | Auth cookie `HttpOnly=True`; CSRF cookie `HttpOnly=False` (intentional double-submit); `Secure`/`SameSite` driven by settings. Runtime is development with `COOKIE_SECURE=false` -> **FAIL for production**; not verified over HTTPS. |
| 4. CORS origins & trusted hosts | **CONFIGURED (code validation), FAIL for production (runtime dev values)** | Production validator rejects wildcard and loopback values. Runtime values are loopback-only -> not production-ready. |
| 5. Trusted proxy & forwarded headers | **PASS (design/config)**; runtime production NOT TESTED | Forwarded headers honored only when direct peer is in explicit trusted-proxy allowlist; otherwise ignored. Proxy sets forwarded headers; prod template hardcodes HTTPS proto. |
| 6. Security headers (HSTS, CSP, X-Content-Type-Options, Referrer-Policy, frame protection) | **PARTIAL / FAIL for production** | Active `nosniff`, `SAMEORIGIN`, `strict-origin-when-cross-origin` verified over HTTP. **HSTS absent** (only in unused prod template); **CSP absent** in both templates. |
| 7. Secrets & debug settings | **FAIL for production (status only)** | Runtime uses development mode with debug enabled and insecure cookies. Secrets are non-placeholder development values; values not disclosed. Production validator enforces production mode, debug off, secure cookies, strong secrets, non-loopback CORS/hosts. |
| 8. HTTP-to-HTTPS redirect | **CONFIGURED (prod template), NOT ACTIVE** | Prod template has 301 redirect; active stack serves `200 OK` with no redirect. |

### Runtime verification summary
- **PASS:** trusted-proxy forwarded-header design/config; active baseline headers verified over HTTP; code-level HttpOnly/CSRF protections present.
- **FAIL (production posture):** HTTPS not active / no TLS certs / handshake fails; development mode and debug enabled; insecure cookies; loopback-only CORS/trusted hosts; no HSTS; no CSP; HTTP-to-HTTPS redirect not active.
- **NOT TESTED:** real HTTPS request success, certificate validity/chain, HSTS/CSP over HTTPS, production-mode runtime validation.

### Prioritized remediation recommendations (not implemented)
1. **P0 - Provision real TLS certificates** and enable the production proxy template; verify a real HTTPS request and certificate chain.
2. **P0 - Switch to production settings**: production env, debug off, secure cookies, unique production secrets, shared rate limiting; verify production validator passes.
3. **P0 - Set real domain allowlists**: non-loopback explicit CORS and trusted hosts; confirm trusted-proxy peer range.
4. **P1 - Add CSP** and align frame protection; keep HSTS only after HTTPS is verified.
5. **P1 - Verify HTTP-to-HTTPS 301 redirect and Secure cookie flags** end-to-end.
6. **P2 - Re-audit runtime headers and forwarded-header handling** under the production HTTPS stack.
