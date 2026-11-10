"""Token derivation and message materialization for verification mail.

The database stores a SHA-256 digest. The outbox stores only a random event
nonce; a separate HMAC derivation key (the configured JWT secret) reconstructs
the bearer token in worker memory so the queued message never contains it.
"""

import base64
import hashlib
import hmac

from app.config import settings

_DOMAIN = b"edugraph/email-verification/v1:"


def verification_token_for_event(event_key: str) -> str:
    nonce = event_key.removeprefix("email-verification:")
    if not nonce or nonce == event_key:
        raise ValueError("Invalid verification event key")
    digest = hmac.new(
        settings.jwt_secret.encode("utf-8"), _DOMAIN + nonce.encode("ascii"), hashlib.sha256
    ).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


def token_digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def materialize_verification_message(notification):
    """Return a worker-only message with a link inserted into its template."""
    from dataclasses import replace

    if notification.notification_type != "email_verification":
        return notification
    token = verification_token_for_event(notification.event_key)
    url = f"{settings.email_verification_base_url}/#/verify-email?token={token}"
    return replace(
        notification,
        text_body=notification.text_body.replace("{{verification_link}}", url),
        html_body=(notification.html_body.replace("{{verification_link}}", url)
                   if notification.html_body else None),
    )
