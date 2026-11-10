"""Explicit CORS (deny-by-default) and baseline security headers.

The app object is a module singleton built with the default deny-by-default
stack; allowed-origin scenarios rebuild the outer middleware inside helpers
that snapshot and restore ``user_middleware``, so no configuration leaks
into other tests.
"""

from fastapi.testclient import TestClient
from starlette.middleware.cors import CORSMiddleware

from app.core.http_security import (
    BASELINE_HEADERS,
    HSTS_VALUE,
    SecurityHeadersMiddleware,
    install_http_security_middleware,
)
from app.main import app

ALLOWED_ORIGIN = "https://allowed.example"


def _assert_baseline_headers(response, *, hsts: bool = False) -> None:
    for name, value in BASELINE_HEADERS.items():
        assert response.headers[name] == value, f"missing/incorrect {name}"
    assert ("strict-transport-security" in response.headers) is hsts


def _rebuild(*, origins: list[str], allow_credentials: bool = False, hsts: bool = False) -> list:
    """Swap the security middleware for a test config; returns the saved stack."""
    saved = list(app.user_middleware)
    # Starlette refuses add_middleware once a stack has been built (earlier
    # tests already ran the app); clearing it lets the next request rebuild.
    app.middleware_stack = None
    app.user_middleware = [
        m for m in saved
        if m.cls not in (CORSMiddleware, SecurityHeadersMiddleware)
    ]
    install_http_security_middleware(
        app, allowed_origins=origins, allow_credentials=allow_credentials, hsts_enabled=hsts
    )
    return saved


def _restore(saved: list) -> None:
    app.user_middleware = saved
    app.middleware_stack = None


class TestDefaultDenyByDefaultStack:
    """No CORS_ALLOWED_ORIGINS configured — the shipped default."""

    def test_successful_response_carries_baseline_headers(self) -> None:
        with TestClient(app) as client:
            response = client.get("/health")
        assert response.status_code == 200
        _assert_baseline_headers(response)

    def test_error_responses_carry_baseline_headers(self) -> None:
        with TestClient(app) as client:
            not_found = client.get("/api/does-not-exist")
            unauthorized = client.get("/api/profile")
            unprocessable = client.post("/api/auth/login", json={})
        for response in (not_found, unauthorized, unprocessable):
            assert response.status_code in (401, 404, 422)
            _assert_baseline_headers(response)

    def test_unapproved_origin_gets_no_cors_access(self) -> None:
        with TestClient(app) as client:
            response = client.get("/health", headers={"Origin": "https://evil.example"})
        assert response.status_code == 200
        assert "access-control-allow-origin" not in response.headers

    def test_preflight_from_unapproved_origin_is_denied(self) -> None:
        with TestClient(app) as client:
            response = client.options(
                "/api/auth/login",
                headers={
                    "Origin": "https://evil.example",
                    "Access-Control-Request-Method": "POST",
                },
            )
        assert "access-control-allow-origin" not in response.headers

    def test_hsts_is_off_by_default(self) -> None:
        with TestClient(app) as client:
            assert "strict-transport-security" not in client.get("/health").headers


class TestAllowedOriginStack:
    def test_allowed_origin_is_echoed_and_varied(self) -> None:
        saved = _rebuild(origins=[ALLOWED_ORIGIN])
        try:
            with TestClient(app) as client:
                response = client.get("/health", headers={"Origin": ALLOWED_ORIGIN})
                other = client.get("/health", headers={"Origin": "https://other.example"})
        finally:
            _restore(saved)
        assert response.headers["access-control-allow-origin"] == ALLOWED_ORIGIN
        assert "origin" in response.headers.get("vary", "").lower()
        assert "access-control-allow-origin" not in other.headers

    def test_credentials_are_not_enabled(self) -> None:
        saved = _rebuild(origins=[ALLOWED_ORIGIN])
        try:
            with TestClient(app) as client:
                simple = client.get("/health", headers={"Origin": ALLOWED_ORIGIN})
                preflight = client.options(
                    "/api/auth/login",
                    headers={
                        "Origin": ALLOWED_ORIGIN,
                        "Access-Control-Request-Method": "POST",
                        "Access-Control-Request-Headers": "authorization,content-type",
                    },
                )
        finally:
            _restore(saved)
        # Bearer tokens travel in headers; credentialed CORS stays off.
        assert "access-control-allow-credentials" not in simple.headers
        assert "access-control-allow-credentials" not in preflight.headers

    def test_preflight_allows_needed_methods_and_headers(self) -> None:
        saved = _rebuild(origins=[ALLOWED_ORIGIN])
        try:
            with TestClient(app) as client:
                response = client.options(
                    "/api/auth/login",
                    headers={
                        "Origin": ALLOWED_ORIGIN,
                        "Access-Control-Request-Method": "POST",
                        "Access-Control-Request-Headers": "authorization, content-type",
                    },
                )
        finally:
            _restore(saved)
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == ALLOWED_ORIGIN
        allowed_methods = response.headers["access-control-allow-methods"].upper()
        assert "POST" in allowed_methods and "GET" in allowed_methods
        allowed_headers = response.headers.get("access-control-allow-headers", "").lower()
        assert "authorization" in allowed_headers and "content-type" in allowed_headers
        # Preflights are answered inside CORSMiddleware; the headers middleware
        # wraps it so they still carry the baseline headers.
        _assert_baseline_headers(response)

    def test_preflight_rejects_unlisted_method_and_headers(self) -> None:
        saved = _rebuild(origins=[ALLOWED_ORIGIN])
        try:
            with TestClient(app) as client:
                bad_method = client.options(
                    "/api/auth/login",
                    headers={
                        "Origin": ALLOWED_ORIGIN,
                        "Access-Control-Request-Method": "TRACE",
                    },
                )
                bad_header = client.options(
                    "/api/auth/login",
                    headers={
                        "Origin": ALLOWED_ORIGIN,
                        "Access-Control-Request-Method": "POST",
                        "Access-Control-Request-Headers": "x-exfiltrate",
                    },
                )
        finally:
            _restore(saved)
        for response in (bad_method, bad_header):
            # Starlette answers failed preflights with 400 "Disallowed CORS …"
            # while still echoing the allowed origin; browsers block the call
            # because the method/header allowlist check fails.
            assert response.status_code == 400
            assert "disallowed" in response.text.lower()
            assert "access-control-allow-origin" in response.headers
            allow_methods = response.headers.get("access-control-allow-methods", "").upper()
            assert "TRACE" not in allow_methods

    def test_retry_after_is_exposed_for_rate_limited_clients(self) -> None:
        saved = _rebuild(origins=[ALLOWED_ORIGIN])
        try:
            with TestClient(app) as client:
                response = client.get("/health", headers={"Origin": ALLOWED_ORIGIN})
        finally:
            _restore(saved)
        exposed = response.headers.get("access-control-expose-headers", "").lower()
        assert "retry-after" in exposed

    def test_hsts_only_when_explicitly_enabled(self) -> None:
        saved = _rebuild(origins=[ALLOWED_ORIGIN], hsts=True)
        try:
            with TestClient(app) as client:
                response = client.get("/health", headers={"Origin": ALLOWED_ORIGIN})
        finally:
            _restore(saved)
        _assert_baseline_headers(response, hsts=True)
        assert response.headers["strict-transport-security"] == HSTS_VALUE
