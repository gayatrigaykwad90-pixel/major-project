"""Brevo transactional email adapter.

Calls the Brevo SMTP/transactional API at https://api.brevo.com/v3/smtp/email.
Authenticates with a server-side API key sent in the ``api-key`` header.

Classifies responses:
- 2xx: accepted for delivery
- 429 / 5xx / timeout: TransientMailError (retryable)
- 400 / 401 / 403 / other 4xx: PermanentMailError (not retryable)

No vendor-specific idempotency header is sent; duplicate delivery protection is
provided by the outbox event-key unique constraint.
"""

from __future__ import annotations

import json
import logging
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.config import settings
from app.services.mail_provider import (
    MailDeliveryError,
    MailMessage,
    MailProvider,
    PermanentMailError,
    TransientMailError,
    register_mail_provider,
)

logger = logging.getLogger(__name__)

BREVO_API_URL = "https://api.brevo.com/v3/smtp/email"
_REQUEST_TIMEOUT_BUFFER = 1.0  # seconds of headroom under the worker lease


class BrevoMailProvider:
    """Brevo transactional email provider adapter."""

    def __init__(
        self,
        api_key: str | None = None,
        sender_email: str | None = None,
        sender_name: str = "EduGraph",
        timeout_seconds: float = 10.0,
    ) -> None:
        self.api_key = api_key or settings.brevo_api_key
        self.sender_email = sender_email or settings.brevo_sender_email
        self.sender_name = sender_name or settings.brevo_sender_name
        self.timeout_seconds = timeout_seconds

    def send(
        self,
        message: MailMessage,
        *,
        timeout_seconds: float,
        idempotency_key: str,
    ) -> None:
        """Send a single email via Brevo's transactional API.

        Raises ``TransientMailError`` for retryable failures and
        ``PermanentMailError`` for rejections that will not succeed on retry.
        """
        if not self.api_key:
            raise PermanentMailError("Brevo API key is not configured")
        if not self.sender_email:
            raise PermanentMailError("Brevo sender email is not configured")

        effective_timeout = min(
            timeout_seconds,
            settings.email_worker_lease_seconds - _REQUEST_TIMEOUT_BUFFER,
        )
        if effective_timeout <= 0:
            effective_timeout = timeout_seconds

        payload = {
            "sender": {"name": self.sender_name, "email": self.sender_email},
            "to": [{"email": message.recipient}],
            "subject": message.subject,
            "textContent": message.text_body,
        }
        if message.html_body:
            payload["htmlContent"] = message.html_body

        body = json.dumps(payload).encode("utf-8")
        req = Request(
            BREVO_API_URL,
            data=body,
            headers={
                "accept": "application/json",
                "content-type": "application/json",
                "api-key": self.api_key,
            },
            method="POST",
        )

        try:
            with urlopen(req, timeout=effective_timeout) as response:
                if 200 <= response.status < 300:
                    return
                # Non-2xx success-range status is unexpected; treat as transient.
                raise TransientMailError(
                    f"Brevo returned unexpected HTTP {response.status}"
                )
        except HTTPError as exc:
            # Brevo error responses carry a JSON body with a message; we do not
            # persist or log that body because it may contain recipient data.
            status = exc.code
            if status == 429 or 500 <= status < 600:
                raise TransientMailError(
                    f"Brevo returned HTTP {status}"
                ) from exc
            if status == 401 or status == 403:
                raise PermanentMailError(
                    f"Brevo rejected credentials (HTTP {status})"
                ) from exc
            if 400 <= status < 500:
                raise PermanentMailError(
                    f"Brevo rejected request (HTTP {status})"
                ) from exc
            raise TransientMailError(f"Brevo returned HTTP {status}") from exc
        except (URLError, OSError) as exc:
            # DNS failure, connection refused, network unreachable, etc.
            raise TransientMailError(f"Brevo network error: {exc}") from exc
        except MailDeliveryError:
            raise
        except Exception as exc:  # pragma: no cover - defensive
            raise TransientMailError(f"Brevo unexpected error: {exc}") from exc


def build_brevo_provider(**_unused_options) -> BrevoMailProvider:
    """Factory for ``create_mail_provider("brevo")``."""
    return BrevoMailProvider()


# Self-register so the provider name "brevo" resolves via create_mail_provider.
register_mail_provider("brevo", build_brevo_provider)
