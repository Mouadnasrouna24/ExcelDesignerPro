# Phase 26 — SSRF Protection for AI URL

**Project:** `ExcelDesignerPro-Web/` (original `HAC78/` untouched)
**Scope:** Server-Side Request Forgery (SSRF) protection for the AI/Ollama endpoint URL (`settings.ai_url`), used by `OllamaClient` in `/api/generate/ai-status` and `/api/generate/ai`.
**Verdict: IMPLEMENTED** — all new tests pass, full backend suite green (277 passed), frontend build passes.

---

## What changed

### New file: `backend/app/core/ssrf.py`
Core SSRF protection module:

- `validate_url(url, *, is_production)` — validates scheme (http/https only), port (safe set `{80, 443, 11434}`), and IP literals directly. Hostname format is checked; DNS resolution is deferred to connect time.
- `safe_request(method, url, *, is_production, timeout, headers, json_body)` — DNS-safe HTTP client built on `http.client` + `ssl` (replaces `requests` for AI outbound requests):
  - Resolves the hostname via `socket.getaddrinfo()` and validates **every** resolved IP address (IPv4 + IPv6).
  - Rejects loopback, private (RFC 1918 / IPv6 unique-local), link-local, multicast, reserved and unspecified addresses.
  - Connects **directly to a validated IP address** (the OS is not allowed to re-resolve at connect time) → no DNS rebinding window.
  - Uses `server_hostname=hostname` for TLS SNI + certificate verification while the TCP connection goes to the validated IP.
  - Redirects are **not followed** (single `http.client` request; a 3xx is returned, never forwarded to a potentially-internal Location).
  - Errors are generic (`SSRFError`) — no internal addresses, ports, or stack details leak.

### Modified: `backend/app/engine/exceldesigner.py`
- `OllamaClient` now accepts `is_production: bool = False` and routes `check_connection()` / `generate()` through `safe_request` instead of `requests.get`/`requests.post`.
- Error messages no longer leak exception detail (`cannot reach Ollama at {base_url}`).

### Modified: `backend/app/api/generate.py`
- Both `OllamaClient` instantiations (`/api/generate/ai-status`, `/api/generate/ai`) pass `is_production=settings.is_production`.

### Modified: `backend/app/schemas/settings.py`
- `SettingsUpdate.ai_url` field validator now calls `validate_url(v, is_production=_settings.is_production)` and rejects non-compliant URLs with `422` ("L'URL IA n'est pas autorisee par la politique de securite.").

### Modified: `backend/tests/test_settings.py`
- `_record_ollama_calls` helper `RecordingOllama.__init__` now accepts `**kwargs` so it remains compatible with the new `is_production` constructor argument (no assertion changes).

### New file: `backend/tests/test_ssrf.py`
48 regression tests covering: public/private/reserved IPv4 literals, public/private/reserved IPv6 literals, localhost allowed in development only, private classes rejected even in development, scheme/port/malformed rejection, hostname DNS deferral, direct connection to validated IP, mixed public/private DNS answers rejected (no connection opened), development loopback vs private, DNS-failure generic errors, HTTPS SNI + validated-IP connection, redirects not followed, JSON body/header handling, and settings-level AI_URL validation in production vs development.

---

## Security policy

| Setting | Development (`APP_ENV=development`) | Production (`APP_ENV=production`) |
|---|---|---|
| Allowed schemes | http, https | http, https |
| Safe ports | 80, 443, 11434 | 80, 443, 11434 |
| Loopback (`127.0.0.0/8`, `::1`) | **allowed** (local Ollama) | **rejected** |
| Private IPv4 (`10/8`, `172.16/12`, `192.168/16`) | rejected | rejected |
| IPv6 unique-local (`fc00::/7`), link-local (`fe80::/10`) | rejected | rejected |
| Multicast, unspecified, reserved | rejected | rejected |
| Hostname DNS | all resolved IPs validated before connect | all resolved IPs validated before connect |
| Redirects | not followed | not followed |

**Localhost Ollama is preserved in development only.** In production, private/loopback AI endpoints are rejected by design; production Ollama must be reached via a public hostname/IP.

### Required environment variables / settings
- `APP_ENV=production` → strict private/loopback rejection (default `development` allows localhost).
- `AI_URL` (`settings.ai_url`) → user-supplied Ollama endpoint; validated on settings update and again before every AI request (defense in depth — no bypass via settings or alternative endpoints).
- `SAFE_PORTS` → module constant in `app/core/ssrf.py` (`{80, 443, 11434}`); adjust there if a new port is required.

---

## Results

- `backend/tests/test_ssrf.py`: **48 passed**
- Full backend suite: **277 passed, 0 failed** (~2 min 35 s)
- Frontend build (`tsc -b && vite build`): **pass** (`dist/index.html` + `dist/assets/`)
- No frontend files were modified (SSRF is backend-only).

## Honest limitations (not claimed as complete protection)

1. **TOCTOU / DNS rebinding residual risk:** `safe_request` resolves DNS once and connects directly to a validated IP, eliminating the rebinding window between lookup and connect for that request. However, a long-lived connection or a hostname whose DNS changes between separate requests is re-resolved and re-validated on each new request (each `safe_request` call re-resolves). This is the best achievable without pinning a connection for the lifetime of the session.
2. **HTTPS to an IP:** TLS SNI/certificate verification uses the original hostname (`server_hostname=hostname`) while TCP connects to the validated IP. If a production Ollama presents a certificate only valid for an IP (not a hostname), TLS verification would fail — by design, fail-closed rather than insecure.
3. **No general-purpose URL fetcher:** protection is scoped to the AI/Ollama endpoint. Other outbound HTTP (if any) is not covered by this module.
4. **Real network/DNS not exercised in tests:** DNS resolution is stubbed in tests; production behavior against a live DNS/Ollama depends on network egress policy being aligned (egress to private/rfc1918 should be blocked from the backend container for defense in depth).
5. **Docker/Compose runtime not available in this environment**, so container-level egress filtering and HTTPS with real certificates could not be end-to-end tested (consistent with Phase 25).

Authentication, CSRF, tenant isolation, and existing AI functionality (local fallback planner, remember/session settings) are preserved.
