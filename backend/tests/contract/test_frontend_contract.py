"""Keep every frontend API call honest about the routes the backend exposes.

``frontend/src/services/*.js`` and the direct ``request()`` calls in ``App.jsx``
are hand-written strings, so nothing in the build catches a renamed or removed
route. This test parses those call sites and checks them against the OpenAPI
schema that ``app.main`` actually publishes.
"""

import re
from pathlib import Path

import pytest

from app.config import settings
from app.main import app

FRONTEND_SRC = Path(__file__).resolve().parents[3] / "frontend" / "src"

CALL = re.compile(r"""\s*(?P<quote>["'`])(?P<path>[^"'`]+)(?P=quote)""")
METHOD = re.compile(r"""(?:json\(\s*["']|method:\s*["'])(?P<method>GET|POST|PUT|PATCH|DELETE)""")
TEMPLATE = re.compile(r"\$\{[^{}]*\}")
PLACEHOLDER = re.compile(r"\{[^{}]*\}")

# Routes the UI does not call; they stay in the API on purpose (documented in
# docs/api/api-specification.md). Listing them here is what makes an accidental
# new "backend only" route show up in review.
INTENTIONALLY_UNREFERENCED = {
    ("GET", "/health"),  # container healthcheck, not a UI call
    ("GET", "/api/documents"),
    ("DELETE", "/api/documents/{document_id}"),
    ("GET", "/api/admin/analytics/classrooms"),
    (
        "GET",
        "/api/admin/enrollment-requests",
    ),  # admin-only: org-wide enrollment list, no UI call yet
    (
        "GET",
        "/api/admin/enrollment-requests/pending-count",
    ),  # admin-only: pending count, no UI call yet
    ("GET", "/api/student/enrollment-requests"),  # student-only: list own requests, no UI call yet
    ("GET", "/api/graph/student/{student_id}"),
    ("GET", "/api/profile/ping"),
    ("GET", "/api/teacher/students/{student_id}/notes"),
    ("PATCH", "/api/teacher/assessments/{assessment_id}"),
    ("DELETE", "/api/profile/certifications/{resource_id}"),
    ("DELETE", "/api/profile/education/{resource_id}"),
    ("DELETE", "/api/profile/internships/{resource_id}"),
    ("DELETE", "/api/profile/projects/{resource_id}"),
    ("GET", "/api/profile/certifications"),
    ("GET", "/api/profile/education"),
    ("GET", "/api/profile/internships"),
    ("GET", "/api/profile/projects"),
    ("POST", "/api/profile/certifications"),
    ("POST", "/api/profile/education"),
    ("POST", "/api/profile/internships"),
    ("POST", "/api/profile/projects"),
    ("PUT", "/api/profile/certifications/{resource_id}"),
    ("PUT", "/api/profile/education/{resource_id}"),
    ("PUT", "/api/profile/internships/{resource_id}"),
    ("PUT", "/api/profile/projects/{resource_id}"),
}

pytestmark = pytest.mark.skipif(
    not FRONTEND_SRC.is_dir(), reason="frontend sources are not installed"
)


# Match request() call sites and extract their path string argument(s).
# Handles: request("/path"), request(cond ? "/a" : "/b").
# The trailing [^)]*\) consumes the rest of the call up to the closing paren.
REQUEST_WITH_PATH = re.compile(
    r"""request\(\s*                                    # request(
        (?:                                            # optional ternary condition before first path
            [^"'\)\?]*?                                # condition text (no quotes, parens, or ?)
            \?\s*                                      # ? and optional whitespace
        )?
        (?P<quote1>["'`])                              # opening quote of first path
        (?P<path1>[^"'`]+)                             # first path
        (?P=quote1)                                    # closing quote
        (?:\s*:\s*                                     # optional ternary else branch
            (?P<quote2>["'`])                          # opening quote of else path
            (?P<path2>[^"'`]+)                         # else path
            (?P=quote2)                                # closing quote
        )?                                             # end optional else branch
        [^)]*\)                                         # rest until closing )
    """,
    re.VERBOSE,
)


def _normalise(path: str) -> str:
    """Collapse path templates and query strings to a comparable shape."""
    return PLACEHOLDER.sub("{}", TEMPLATE.sub("{}", path.split("?")[0]))


def _schema_operations() -> set[tuple[str, str]]:
    operations = set()
    for path, item in app.openapi()["paths"].items():
        for method in item:
            if method in {"get", "post", "put", "patch", "delete"}:
                operations.add((method.upper(), _normalise(path)))
    return operations


def _frontend_calls() -> set[tuple[str, str]]:
    """Collect ``request("<path>", ...)`` call sites and the verb used with each.

    Handles both direct calls (``request("/path")``) and ternary branches
    (``request(cond ? "/a" : "/b")``). Only strings that are actual arguments
    to ``request()`` are considered, so client-side route strings in the same
    source file are not mistaken for API paths.
    """
    calls = set()
    for source in sorted(FRONTEND_SRC.rglob("*.js")) + sorted(FRONTEND_SRC.rglob("*.jsx")):
        text = source.read_text(encoding="utf-8")
        for match in REQUEST_WITH_PATH.finditer(text):
            method_match = METHOD.search(match.group(0))
            verb = method_match.group("method") if method_match else "GET"
            for path in (match.group("path1"), match.group("path2")):
                if path is None:
                    continue
                if not path.startswith("/"):
                    continue
                path = _normalise(path)
                if not path.startswith(settings.api_prefix):
                    path = f"{settings.api_prefix}{path}"
                calls.add((verb, path))
    return calls


def test_frontend_targets_the_configured_api_prefix() -> None:
    api_client = (FRONTEND_SRC / "services" / "api.js").read_text(encoding="utf-8")
    assert f"`${{API_BASE}}{settings.api_prefix}${{path}}" in api_client, (
        "frontend/src/services/api.js must build URLs with the backend api_prefix"
    )


def test_every_frontend_call_resolves_to_a_route() -> None:
    calls = _frontend_calls()
    assert len(calls) >= 20, "frontend call parser found too few routes; the regex is out of date"
    missing = sorted(calls - _schema_operations())
    assert not missing, f"frontend calls routes the backend does not expose: {missing}"


def test_backend_exposes_no_unlisted_routes_beyond_the_frontend() -> None:
    intentional = {(verb, _normalise(path)) for verb, path in INTENTIONALLY_UNREFERENCED}
    unexpected = sorted(_schema_operations() - _frontend_calls() - intentional)
    assert not unexpected, (
        f"new routes are neither used by the UI nor listed as intentional: {unexpected}"
    )


# --- Regression tests for path-prefix normalization (fix for double-prefix bug) ---


def test_normalise_applies_api_prefix_exactly_once_to_unprefixed_path():
    """An unprefixed path must get the api_prefix applied exactly once."""
    path = "/admin/analytics/overview"
    normalised = _normalise(path)
    prefixed = f"{settings.api_prefix}{normalised}"
    assert not prefixed.startswith(f"{settings.api_prefix}{settings.api_prefix}")
    assert prefixed == "/api/admin/analytics/overview"


def test_normalise_does_not_double_prefix_already_prefixed_path():
    """A path that already starts with api_prefix must not get it prepended again."""
    path = "/api/admin/analytics/overview"
    normalised = _normalise(path)
    prefixed = (
        normalised
        if normalised.startswith(settings.api_prefix)
        else f"{settings.api_prefix}{normalised}"
    )
    assert prefixed == "/api/admin/analytics/overview"
    assert not prefixed.startswith(f"{settings.api_prefix}{settings.api_prefix}")


def test_frontend_calls_resolves_admin_analytics_without_double_prefix():
    """The admin analytics overview endpoint must appear exactly once, not double-prefixed."""
    calls = _frontend_calls()
    assert ("GET", "/api/admin/analytics/overview") in calls, (
        f"expected ('GET', '/api/admin/analytics/overview') in frontend calls, got: {sorted(calls)}"
    )
    assert ("GET", "/api/api/admin/analytics/overview") not in calls, (
        f"double-prefixed path must not appear in frontend calls: {sorted(calls)}"
    )


# --- Regression tests for conditional / ternary API path detection ---


def test_request_with_path_detects_ternary_branches() -> None:
    """REQUEST_WITH_PATH must capture both branches of a ternary in request()."""
    text = 'request(student ? "/student/classrooms" : "/teacher/enrollment-requests")'
    matches = list(REQUEST_WITH_PATH.finditer(text))
    assert len(matches) == 1
    m = matches[0]
    assert m.group("path1") == "/student/classrooms"
    assert m.group("path2") == "/teacher/enrollment-requests"


def test_request_with_path_ignores_non_request_quoted_strings() -> None:
    """Quoted strings that are not request() arguments must not be captured."""
    text = 't = route.path[0] ? "/" : null; request("/api/real/path")'
    matches = list(REQUEST_WITH_PATH.finditer(text))
    assert len(matches) == 1
    assert matches[0].group("path1") == "/api/real/path"


def test_frontend_calls_detects_conditional_api_paths() -> None:
    """Both branches of a conditional API path (ternary in EnrollmentPanel.jsx) must be detected."""
    calls = _frontend_calls()
    assert ("GET", "/api/student/classrooms") in calls, (
        f"expected ('GET', '/api/student/classrooms') in frontend calls, got: {sorted(calls)}"
    )
    assert ("GET", "/api/teacher/enrollment-requests") in calls, (
        f"expected ('GET', '/api/teacher/enrollment-requests') in frontend calls, got: {sorted(calls)}"
    )
