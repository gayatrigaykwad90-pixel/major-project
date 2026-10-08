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
    ("GET", "/api/admin/analytics/classrooms"),
    ("GET", "/api/teacher/classrooms"),
    ("GET", "/api/graph/skills"),
    ("GET", "/api/teacher/assessments"),
    ("GET", "/api/graph/student/{student_id}"),
    ("GET", "/api/profile/ping"),
    ("GET", "/api/teacher/students/{student_id}/notes"),
    ("GET", "/api/teacher/assessments/{assessment_id}"),
    ("PATCH", "/api/teacher/assessments/{assessment_id}"),
    ("POST", "/api/teacher/assessments"),
    ("POST", "/api/teacher/assessments/{assessment_id}/questions"),
    ("DELETE", "/api/teacher/assessments/{assessment_id}/questions/{question_id}"),
    ("POST", "/api/teacher/assessments/{assessment_id}/attempts/{attempt_id}/override"),
    ("POST", "/api/teacher/assessments/{assessment_id}/publish"),
    ("POST", "/api/teacher/assessments/{assessment_id}/unpublish"),
    ("GET", "/api/assessments"),
    ("GET", "/api/assessments/attempts/{attempt_id}"),
    ("GET", "/api/assessments/{assessment_id}/attempts"),
    ("POST", "/api/assessments/attempts/{attempt_id}/submit"),
    ("POST", "/api/assessments/{assessment_id}/attempts"),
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
    ("PUT", "/api/assessments/attempts/{attempt_id}/answers"),
}

pytestmark = pytest.mark.skipif(
    not FRONTEND_SRC.is_dir(), reason="frontend sources are not installed"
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

    The source is split on ``request(`` so that a line holding two calls
    (``Promise.all([request(a), request(b)])``) yields both, and the verb is read
    only from the options of that one call.
    """
    calls = set()
    for source in sorted(FRONTEND_SRC.rglob("*.js")) + sorted(FRONTEND_SRC.rglob("*.jsx")):
        for chunk in source.read_text(encoding="utf-8").split("request(")[1:]:
            this_call = chunk.split("request(")[0]
            literal = CALL.match(this_call)
            if literal is None:
                continue
            method = METHOD.search(this_call)
            verb = method.group("method") if method else "GET"
            calls.add((verb, f"{settings.api_prefix}{_normalise(literal.group('path'))}"))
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
