"""Explicit CORS policy and baseline HTTP security headers.

Cross-origin access is denied by default: with no configured origins the CORS
middleware never emits ``Access-Control-Allow-Origin``, so browsers block every
cross-origin call. The shipped topologies are same-origin — the Vite dev proxy
(``/api`` → backend) and the production nginx proxy — and need no allowlist;
operators only set ``CORS_ALLOWED_ORIGINS`` for split-domain deployments.

CORS is browser metadata, not authentication. It never substitutes for the
server-side authorization every request already goes through (bearer token →
persisted role), and enabling it changes nothing about who may call the API
outside a browser.

Headers are applied inside the app so direct exposures (no proxy) still carry
them. ``Caddyfile.production`` sets the same three baseline headers at the
edge with set semantics, so proxied responses keep exactly one copy of each —
no duplicates, no conflicts. HSTS stays at the TLS-terminating proxy by
default and is only emitted when ``SECURITY_HSTS_ENABLED=true``.

A Content-Security-Policy is intentionally NOT set here: this app serves JSON
plus Swagger UI (which loads CDN assets), and CSP belongs on the documents a
browser renders — see docs/production-deployment.md for the recommended
frontend CSP and the Swagger caveat.
"""

from starlette.applications import Starlette
from starlette.datastructures import MutableHeaders
from starlette.middleware.cors import CORSMiddleware
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.config import parse_cors_origins, settings

BASELINE_HEADERS = {
    "x-content-type-options": "nosniff",
    "x-frame-options": "DENY",
    "referrer-policy": "strict-origin-when-cross-origin",
}

# Only meaningful when the API itself terminates HTTPS; the proxy owns it else.
HSTS_VALUE = "max-age=31536000; includeSubDomains"

# The exact surface the API exposes cross-origin: every router method the
# frontend calls, and the two request headers a bearer-token client sends.
ALLOWED_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]
ALLOWED_HEADERS = ["Authorization", "Content-Type"]
# 429 responses advertise their cooldown via Retry-After; browsers may only
# read response headers a server explicitly exposes cross-origin.
EXPOSED_HEADERS = ["Retry-After"]
PREFLIGHT_MAX_AGE = 600


class SecurityHeadersMiddleware:
    """Attach baseline headers to every HTTP response — errors included.

    Pure ASGI (no ``BaseHTTPMiddleware``) so streaming responses and the
    middleware stack around CORSMiddleware are unaffected.
    """

    def __init__(self, app: ASGIApp, *, hsts_enabled: bool = False) -> None:
        self.app = app
        self.hsts_enabled = hsts_enabled

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                for name, value in BASELINE_HEADERS.items():
                    headers[name] = value
                if self.hsts_enabled:
                    headers["strict-transport-security"] = HSTS_VALUE
            await send(message)

        await self.app(scope, receive, send_with_headers)


def install_http_security_middleware(
    app: Starlette,
    *,
    allowed_origins: list[str] | None = None,
    allow_credentials: bool | None = None,
    hsts_enabled: bool | None = None,
) -> None:
    """Install CORS first, then headers, so preflight responses carry both.

    Starlette runs the most recently added middleware outermost; preflights
    are answered inside CORSMiddleware without reaching the app, so the
    headers middleware must wrap it.
    """
    origins = (
        parse_cors_origins(settings.cors_allowed_origins)
        if allowed_origins is None
        else allowed_origins
    )
    credentials = settings.cors_allow_credentials if allow_credentials is None else allow_credentials
    hsts = settings.security_hsts_enabled if hsts_enabled is None else hsts_enabled
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=credentials,
        allow_methods=ALLOWED_METHODS,
        allow_headers=ALLOWED_HEADERS,
        expose_headers=EXPOSED_HEADERS,
        max_age=PREFLIGHT_MAX_AGE,
    )
    app.add_middleware(SecurityHeadersMiddleware, hsts_enabled=hsts)
