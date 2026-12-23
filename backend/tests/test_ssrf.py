"""Regression tests for SSRF protection of AI (Ollama) endpoints.

Covers:
- URL validation (IPv4/IPv6 literals: public, private, loopback, link-local,
  multicast, reserved, unspecified) in production vs development.
- Hostname DNS resolution: every resolved IP validated before connecting;
  mixed public/private DNS answers rejected.
- Direct connection to a validated IP (no DNS rebinding at connect time).
- Redirects not followed.
- Clear, generic errors (no internal addresses leaked).
- Settings AI_URL validation in production/development.
"""

import socket
from unittest import mock

import pytest

from app.core import ssrf as ssrf_mod
from app.core.ssrf import SSRFError, safe_request, validate_url
from tests.conftest import csrf_headers, register_and_login


class _FakeResponse:
    def __init__(self, status=200, text=b'{}', headers=None):
        self.status = status
        self._text = text
        self._headers = headers or {}

    def read(self):
        return self._text

    def getheaders(self):
        return list(self._headers.items())


class _FakeConn:
    instances = []

    def __init__(self, host, port, **kwargs):
        self.host = host
        self.port = port
        self.kwargs = kwargs
        self.calls = []
        _FakeConn.instances.append(self)

    def request(self, method, path, body=None, headers=None):
        self.calls.append((method, path, body, dict(headers or {})))

    def getresponse(self):
        return _FakeResponse()

    def close(self):
        pass


def _addrinfo(*ips, port=11434, family=socket.AF_INET):
    infos = []
    for ip in ips:
        sockaddr = (ip, port, 0, 0) if family == socket.AF_INET6 else (ip, port)
        infos.append((family, socket.SOCK_STREAM, 6, "", sockaddr))
    return infos


def _patch(monkeypatch, ips, port=11434, family=socket.AF_INET, gaierror=False):
    if gaierror:
        monkeypatch.setattr(
            ssrf_mod.socket, "getaddrinfo",
            lambda *a, **k: (_ for _ in ()).throw(socket.gaierror("fail")),
        )
    else:
        monkeypatch.setattr(
            ssrf_mod.socket, "getaddrinfo",
            lambda *a, **k: _addrinfo(*ips, port=port, family=family),
        )
    monkeypatch.setattr(ssrf_mod.http.client, "HTTPConnection", _FakeConn)
    monkeypatch.setattr(ssrf_mod.http.client, "HTTPSConnection", _FakeConn)
    _FakeConn.instances = []


# ── validate_url: IP literals ─────────────────────────────────────────────

@pytest.mark.parametrize("url", [
    "http://8.8.8.8:80",
    "https://1.1.1.1:443",
    "http://93.184.216.34:11434",
])
def test_validate_url_public_ipv4_allowed(url):
    assert validate_url(url, is_production=True) == url


@pytest.mark.parametrize("url", [
    "http://127.0.0.1:11434",
    "http://127.0.0.1:80",
    "http://10.0.0.1:80",
    "http://172.16.0.1:443",
    "http://192.168.1.1:11434",
    "http://169.254.169.254:80",
    "http://224.0.0.1:80",
    "http://0.0.0.0:80",
    "http://240.0.0.1:80",
    "http://255.255.255.255:80",
])
def test_validate_url_dangerous_ipv4_rejected_production(url):
    with pytest.raises(SSRFError):
        validate_url(url, is_production=True)


@pytest.mark.parametrize("url", [
    "http://127.0.0.1:11434",
])
def test_validate_url_loopback_allowed_development(url):
    assert validate_url(url, is_production=False) == url


@pytest.mark.parametrize("url", [
    "http://10.0.0.1:80",
    "http://192.168.1.1:11434",
    "http://169.254.169.254:80",
])
def test_validate_url_private_rejected_even_development(url):
    # Development only preserves loopback; other private classes stay rejected.
    with pytest.raises(SSRFError):
        validate_url(url, is_production=False)


# ── validate_url: IPv6 literals ───────────────────────────────────────────

@pytest.mark.parametrize("url", [
    "http://[2001:4860:4860::8888]:443",
    "https://[2606:4700:4700::1111]:443",
    "http://[2001:4860:4860::8844]:11434",
])
def test_validate_url_public_ipv6_allowed(url):
    assert validate_url(url, is_production=True) == url


@pytest.mark.parametrize("url", [
    "http://[::1]:11434",
    "http://[::1]:80",
    "http://[fc00::1]:443",
    "http://[fe80::1]:11434",
    "http://[ff02::1]:80",
    "http://[::]:80",
])
def test_validate_url_dangerous_ipv6_rejected_production(url):
    with pytest.raises(SSRFError):
        validate_url(url, is_production=True)


def test_validate_url_ipv6_loopback_allowed_development():
    assert validate_url("http://[::1]:11434", is_production=False) == "http://[::1]:11434"


# ── validate_url: schemes, ports, malformed ───────────────────────────────

@pytest.mark.parametrize("url", [
    "ftp://example.com",
    "file:///etc/passwd",
    "gopher://127.0.0.1",
    "http://evil.example:9999",
    "https://evil.example:22",
    "not-a-url",
    "http://",
    "https://",
])
def test_validate_url_bad_scheme_port_or_host(url):
    with pytest.raises(SSRFError):
        validate_url(url, is_production=True)


def test_validate_url_hostname_deferred_no_dns():
    # Hostnames are not DNS-resolved at validation time (resolution happens
    # right before connecting in safe_request).
    assert validate_url(
        "https://ollama.example.com:11434", is_production=True
    ) == "https://ollama.example.com:11434"


# ── safe_request: connects to validated IP, no rebinding, no redirects ----

def test_safe_request_connects_to_validated_ip(monkeypatch):
    _patch(monkeypatch, ["93.184.216.34"])
    resp = safe_request("GET", "http://example.com/", is_production=True, timeout=5)
    assert resp.status_code == 200
    assert _FakeConn.instances[-1].host == "93.184.216.34"
    assert _FakeConn.instances[-1].port == 80
    assert _FakeConn.instances[-1].calls[0][3]["Host"] == "example.com"


def test_safe_request_validates_every_resolved_ip_mixed_answers(monkeypatch):
    # One public + one private address: must reject before connecting.
    _patch(monkeypatch, ["93.184.216.34", "10.0.0.5"])
    with pytest.raises(SSRFError):
        safe_request("GET", "http://example.com/", is_production=True, timeout=5)
    assert not _FakeConn.instances  # no connection opened


def test_safe_request_development_loopback_only(monkeypatch):
    _patch(monkeypatch, ["127.0.0.1"])
    resp = safe_request("GET", "http://localhost:11434/", is_production=False, timeout=5)
    assert resp.status_code == 200
    assert _FakeConn.instances[-1].host == "127.0.0.1"


def test_safe_request_development_private_rejected(monkeypatch):
    _patch(monkeypatch, ["10.0.0.5"])
    with pytest.raises(SSRFError):
        safe_request("GET", "http://10.0.0.5:11434/", is_production=False, timeout=5)


def test_safe_request_dns_failure_generic_error(monkeypatch):
    _patch(monkeypatch, [], gaierror=True)
    with pytest.raises(SSRFError) as exc:
        safe_request("GET", "http://doesnotexist.example/", is_production=True, timeout=5)
    assert "10." not in str(exc.value) and "127." not in str(exc.value)


def test_safe_request_https_uses_validated_ip_and_sni_hostname(monkeypatch):
    _patch(monkeypatch, ["93.184.216.34"], port=443, family=socket.AF_INET)
    resp = safe_request("GET", "https://example.com/", is_production=True, timeout=5)
    assert resp.status_code == 200
    conn = _FakeConn.instances[-1]
    assert conn.host == "93.184.216.34"
    assert conn.port == 443
    assert conn.kwargs.get("server_hostname") == "example.com"
    assert "context" in conn.kwargs


def test_safe_request_redirects_not_followed(monkeypatch):
    _patch(monkeypatch, ["93.184.216.34"])
    _FakeConn.getresponse = lambda self: _FakeResponse(
        status=302, text=b"", headers={"Location": "http://127.0.0.1/internal"})
    resp = safe_request("GET", "http://example.com/", is_production=True, timeout=5)
    assert resp.status_code == 302
    assert len(_FakeConn.instances[-1].calls) == 1


def test_safe_request_response_json_and_raise_for_status(monkeypatch):
    _patch(monkeypatch, ["93.184.216.34"])
    _FakeConn.getresponse = lambda self: _FakeResponse(
        status=200, text=b'{"ok": true}', headers={"Content-Type": "application/json"})
    resp = safe_request("GET", "http://example.com/", is_production=True, timeout=5)
    assert resp.json() == {"ok": True}
    assert resp.text == '{"ok": true}'

    _FakeConn.getresponse = lambda self: _FakeResponse(status=404, text=b"not found")
    with pytest.raises(Exception):
        safe_request("GET", "http://example.com/", is_production=True, timeout=5).raise_for_status()


def test_safe_request_sends_json_body(monkeypatch):
    _patch(monkeypatch, ["93.184.216.34"])
    safe_request("POST", "http://example.com/api/generate", is_production=True, timeout=5,
                 json_body={"model": "m", "prompt": "hi"})
    _, _, body, headers = _FakeConn.instances[-1].calls[0]
    assert body is not None
    assert headers["Content-Type"] == "application/json"


# ── settings AI_URL validation ────────────────────────────────────────────

def test_settings_reject_private_ai_url_in_production(client, monkeypatch):
    from app.core.config import settings as cfg
    monkeypatch.setattr(cfg, "app_env", "production")
    register_and_login(client, "ssrf-prod@example.com", "Password123!", "SSRF Prod")
    r = client.put(
        "/api/settings",
        json={"ai_url": "http://127.0.0.1:11434"},
        headers=csrf_headers(client),
    )
    assert r.status_code == 422, r.text


def test_settings_allows_public_ai_url(client):
    register_and_login(client, "ssrf-pub@example.com", "Password123!", "SSRF Pub")
    r = client.put(
        "/api/settings",
        json={"ai_url": "https://ollama.example.com:11434"},
        headers=csrf_headers(client),
    )
    assert r.status_code == 200, r.text
    assert r.json()["ai_url"] == "https://ollama.example.com:11434"


def test_settings_allows_loopback_ai_url_development(client):
    register_and_login(client, "ssrf-dev@example.com", "Password123!", "SSRF Dev")
    r = client.put(
        "/api/settings",
        json={"ai_url": "http://127.0.0.1:11434"},
        headers=csrf_headers(client),
    )
    assert r.status_code == 200, r.text
    assert r.json()["ai_url"] == "http://127.0.0.1:11434"
