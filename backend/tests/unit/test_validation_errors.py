"""Validation responses must not reflect credential-like submitted values."""

import asyncio
import json

import pytest
from fastapi import Request
from fastapi.exceptions import RequestValidationError
from pydantic import ValidationError

from app.main import validation_error_handler
from app.schemas.auth import EmailVerificationRequest


def _request():
    return Request({"type": "http", "method": "POST", "headers": [], "query_string": b""})


@pytest.mark.parametrize("token", ["bad-secret", "x" * 300])
def test_invalid_verification_token_is_not_echoed_in_422(token):
    try:
        EmailVerificationRequest(token=token)
    except ValidationError as validation_error:
        error = RequestValidationError(validation_error.errors(), body={"token": token})
    else:  # pragma: no cover - these values are invalid by schema contract
        pytest.fail("test value unexpectedly passed token validation")

    response = asyncio.run(validation_error_handler(_request(), error))
    body = response.body.decode("utf-8")
    payload = json.loads(body)

    assert response.status_code == 422
    assert token not in body
    assert payload["error_code"] == "VALIDATION_ERROR"
    assert payload["errors"][0]["loc"] == ["token"]
    assert "msg" in payload["errors"][0]
    assert "input" not in payload["errors"][0]
    assert "ctx" not in payload["errors"][0]
    assert "url" not in payload["errors"][0]


def test_nested_error_context_and_message_are_sanitized():
    token = "nested-verification-secret-value"
    error = RequestValidationError(
        [
            {
                "type": "value_error",
                "loc": ("body", "profile", "token"),
                "msg": f"Invalid credential {token}",
                "input": {"token": token},
                "ctx": {"error": ValueError(token)},
                "url": "https://errors.pydantic.dev/example",
            }
        ],
        body={"profile": {"token": token}},
    )

    response = asyncio.run(validation_error_handler(_request(), error))
    body = response.body.decode("utf-8")
    payload = json.loads(body)

    assert token not in body
    assert "pydantic.dev" not in body
    assert "ctx" not in payload["errors"][0]
    assert "url" not in payload["errors"][0]
    assert payload["errors"][0]["loc"] == ["body", "profile", "token"]
    assert "[redacted]" in payload["errors"][0]["msg"]
