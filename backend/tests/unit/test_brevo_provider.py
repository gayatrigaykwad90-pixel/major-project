"""Tests for the Brevo transactional email adapter.

All HTTP calls are mocked; no real emails are sent and no real Brevo API key
is required.
"""

from http.client import HTTPResponse
from urllib.error import HTTPError
from io import BytesIO
from unittest.mock import patch

import pytest

from app.services.brevo_provider import BREVO_API_URL, BrevoMailProvider
from app.services.mail_provider import (
    MailMessage,
    PermanentMailError,
    TransientMailError,
)


class _FakeHTTPResponse:
    """A minimal urllib response stand-in for urlopen mocking."""

    def __init__(self, status: int, body: bytes = b"", reason: str = "OK"):
        self.status = status
        self.reason = reason
        self._body = BytesIO(body)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self):
        return self._body.read()


def _make_urlopen(status: int, body: bytes = b"", reason: str = "OK"):
    """Return a mock urlopen that yields a response of the given status."""

    def _urlopen(req, timeout=None):
        assert req.method == "POST"
        assert req.full_url == BREVO_API_URL
        # Header keys are case-insensitive; check case-insensitively.
        assert any(k.lower() == "api-key" for k in req.headers)
        return _FakeHTTPResponse(status, body, reason)

    return _urlopen


def _make_http_error(status: int, reason: str, body: bytes = b"{}") -> HTTPError:
    """Build an HTTPError for a failed Brevo response."""
    return HTTPError(BREVO_API_URL, status, reason, None, BytesIO(body))


def test_successful_delivery_200():
    with patch("app.services.brevo_provider.urlopen", _make_urlopen(200)):
        provider = BrevoMailProvider(
            api_key="test-key", sender_email="sender@example.test"
        )
        provider.send(
            MailMessage(
                recipient="student@example.test",
                subject="Verify your email",
                text_body="Click here to verify",
            ),
            timeout_seconds=10,
            idempotency_key="event-123",
        )


def test_invalid_api_key_401_is_permanent():
    with patch(
        "app.services.brevo_provider.urlopen",
        side_effect=_make_http_error(401, "Unauthorized"),
    ):
        provider = BrevoMailProvider(
            api_key="bad-key", sender_email="sender@example.test"
        )
        with pytest.raises(PermanentMailError, match="rejected credentials"):
            provider.send(
                MailMessage(
                    recipient="student@example.test",
                    subject="Verify",
                    text_body="Click here",
                ),
                timeout_seconds=10,
                idempotency_key="event-123",
            )


def test_sender_rejection_400_is_permanent():
    with patch(
        "app.services.brevo_provider.urlopen",
        side_effect=_make_http_error(400, "Bad Request"),
    ):
        provider = BrevoMailProvider(
            api_key="test-key", sender_email="unverified@example.test"
        )
        with pytest.raises(PermanentMailError, match="rejected request"):
            provider.send(
                MailMessage(
                    recipient="student@example.test",
                    subject="Verify",
                    text_body="Click here",
                ),
                timeout_seconds=10,
                idempotency_key="event-123",
            )


def test_rate_limit_429_is_transient():
    with patch(
        "app.services.brevo_provider.urlopen",
        side_effect=_make_http_error(429, "Too Many Requests"),
    ):
        provider = BrevoMailProvider(
            api_key="test-key", sender_email="sender@example.test"
        )
        with pytest.raises(TransientMailError, match="HTTP 429"):
            provider.send(
                MailMessage(
                    recipient="student@example.test",
                    subject="Verify",
                    text_body="Click here",
                ),
                timeout_seconds=10,
                idempotency_key="event-123",
            )


def test_server_error_5xx_is_transient():
    for status in (500, 502, 503, 504):
        with patch(
            "app.services.brevo_provider.urlopen",
            side_effect=_make_http_error(status, "Server Error"),
        ):
            provider = BrevoMailProvider(
                api_key="test-key", sender_email="sender@example.test"
            )
            with pytest.raises(TransientMailError, match=f"HTTP {status}"):
                provider.send(
                    MailMessage(
                        recipient="student@example.test",
                        subject="Verify",
                        text_body="Click here",
                    ),
                    timeout_seconds=10,
                    idempotency_key="event-123",
                )


def test_timeout_is_transient():
    import socket

    with patch(
        "app.services.brevo_provider.urlopen",
        side_effect=socket.timeout("timed out"),
    ):
        provider = BrevoMailProvider(
            api_key="test-key", sender_email="sender@example.test"
        )
        with pytest.raises(TransientMailError, match="network error"):
            provider.send(
                MailMessage(
                    recipient="student@example.test",
                    subject="Verify",
                    text_body="Click here",
                ),
                timeout_seconds=10,
                idempotency_key="event-123",
            )


def test_missing_api_key_is_permanent():
    provider = BrevoMailProvider(api_key=None, sender_email="sender@example.test")
    with pytest.raises(PermanentMailError, match="API key is not configured"):
        provider.send(
            MailMessage(
                recipient="student@example.test",
                subject="Verify",
                text_body="Click here",
            ),
            timeout_seconds=10,
            idempotency_key="event-123",
        )


def test_missing_sender_email_is_permanent():
    provider = BrevoMailProvider(api_key="test-key", sender_email=None)
    with pytest.raises(PermanentMailError, match="sender email is not configured"):
        provider.send(
            MailMessage(
                recipient="student@example.test",
                subject="Verify",
                text_body="Click here",
            ),
            timeout_seconds=10,
            idempotency_key="event-123",
        )


def test_payload_contains_sender_and_recipient():
    captured = {}

    def _capturing_urlopen(req, timeout=None):
        captured["body"] = req.data
        captured["headers"] = dict(req.header_items())
        return _FakeHTTPResponse(200)

    with patch("app.services.brevo_provider.urlopen", _capturing_urlopen):
        provider = BrevoMailProvider(
            api_key="test-key",
            sender_email="sender@example.test",
            sender_name="EduGraph Test",
        )
        provider.send(
            MailMessage(
                recipient="student@example.test",
                subject="Verify your email",
                text_body="Click here to verify",
                html_body="<p>Click here to verify</p>",
            ),
            timeout_seconds=10,
            idempotency_key="event-123",
        )

    import json

    payload = json.loads(captured["body"])
    assert payload["sender"] == {"name": "EduGraph Test", "email": "sender@example.test"}
    assert payload["to"] == [{"email": "student@example.test"}]
    assert payload["subject"] == "Verify your email"
    assert payload["textContent"] == "Click here to verify"
    assert payload["htmlContent"] == "<p>Click here to verify</p>"
    assert any(k.lower() == "api-key" for k in captured["headers"])


def test_403_is_permanent():
    with patch(
        "app.services.brevo_provider.urlopen",
        side_effect=_make_http_error(403, "Forbidden"),
    ):
        provider = BrevoMailProvider(
            api_key="test-key", sender_email="sender@example.test"
        )
        with pytest.raises(PermanentMailError, match="rejected credentials"):
            provider.send(
                MailMessage(
                    recipient="student@example.test",
                    subject="Verify",
                    text_body="Click here",
                ),
                timeout_seconds=10,
                idempotency_key="event-123",
            )


def test_4xx_other_than_401_403_429_is_permanent():
    with patch(
        "app.services.brevo_provider.urlopen",
        side_effect=_make_http_error(404, "Not Found"),
    ):
        provider = BrevoMailProvider(
            api_key="test-key", sender_email="sender@example.test"
        )
        with pytest.raises(PermanentMailError, match="rejected request"):
            provider.send(
                MailMessage(
                    recipient="student@example.test",
                    subject="Verify",
                    text_body="Click here",
                ),
                timeout_seconds=10,
                idempotency_key="event-123",
            )