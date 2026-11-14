"""Outbox worker: single-shot or continuous email delivery."""

import logging
import signal
import time
from dataclasses import dataclass
from datetime import datetime, timezone

from app.config import settings
from app.database import SessionLocal
from app.services.email_verification import materialize_verification_message
from app.services.mail_provider import (
    FakeMailProvider,
    MailProvider,
    PermanentMailError,
    create_mail_provider,
)
from app.services.notification_outbox import (
    ClaimedNotification,
    claim_notifications,
    mark_failed,
    mark_sent,
)

logger = logging.getLogger(__name__)

IDLE_SLEEP_SECONDS = 5.0
_stop_requested = False


def _request_stop(_signum=None, _frame=None) -> None:
    global _stop_requested
    _stop_requested = True


@dataclass(frozen=True, slots=True)
class WorkerSummary:
    claimed: int = 0
    sent: int = 0
    retryable: int = 0
    permanently_failed: int = 0
    lease_lost: int = 0


def run_once(
    session_factory,
    provider: MailProvider,
    *,
    batch_size: int | None = None,
    max_attempts: int | None = None,
    lease_seconds: int | None = None,
    timeout_seconds: float | None = None,
    retry_base_seconds: int | None = None,
    retry_max_seconds: int | None = None,
    now: datetime | None = None,
) -> WorkerSummary:
    """Claim and deliver one bounded batch; business requests never wait here."""
    current = now or datetime.now(timezone.utc)
    limit = settings.email_max_attempts if max_attempts is None else max_attempts
    batch_limit = settings.email_worker_batch_size if batch_size is None else batch_size
    lease_duration = settings.email_worker_lease_seconds if lease_seconds is None else lease_seconds
    timeout = settings.email_timeout_seconds if timeout_seconds is None else timeout_seconds
    retry_base = (
        settings.email_retry_base_seconds if retry_base_seconds is None else retry_base_seconds
    )
    retry_cap = settings.email_retry_max_seconds if retry_max_seconds is None else retry_max_seconds
    if settings.app_env.strip().lower() == "production" and isinstance(provider, FakeMailProvider):
        raise ValueError("The fake mail provider is not permitted in production")
    if timeout <= 0 or retry_base < 1 or retry_cap < 1 or lease_duration < 1:
        raise ValueError("timeout, lease, and retry delays must be positive")
    if timeout >= lease_duration:
        raise ValueError("provider timeout must be shorter than the worker lease")
    notifications = claim_notifications(
        session_factory,
        batch_size=batch_limit,
        max_attempts=limit,
        lease_seconds=lease_duration,
        now=current,
    )
    sent = retryable = permanently_failed = lease_lost = 0
    for notification in notifications:
        try:
            delivery = materialize_verification_message(notification)
            provider.send(
                _mail_message(delivery),
                timeout_seconds=timeout,
                idempotency_key=notification.event_key,
            )
        except Exception as exc:  # Provider errors must not escape into business transactions.
            permanent = isinstance(exc, PermanentMailError)
            state = mark_failed(
                session_factory,
                notification,
                exc,
                permanent=permanent,
                max_attempts=limit,
                retry_base_seconds=retry_base,
                retry_max_seconds=retry_cap,
                now=current,
            )
            if state == "retryable":
                retryable += 1
            else:
                permanently_failed += 1
            # Never log recipient, body, provider exception text, or credentials.
            logger.warning(
                "email delivery failed outbox_id=%s type=%s error_class=%s state=%s",
                notification.id,
                notification.notification_type,
                type(exc).__name__,
                state,
            )
            continue

        if mark_sent(session_factory, notification, now=current):
            sent += 1
            logger.info("email delivery accepted outbox_id=%s type=%s",
                        notification.id, notification.notification_type)
        else:
            # A lease expired/reassigned while the provider call was in flight.
            # The old worker must not overwrite the newer claim's state.
            lease_lost += 1
            logger.warning("email delivery lease lost outbox_id=%s type=%s",
                           notification.id, notification.notification_type)
    return WorkerSummary(
        claimed=len(notifications), sent=sent, retryable=retryable,
        permanently_failed=permanently_failed, lease_lost=lease_lost,
    )


def _mail_message(notification: ClaimedNotification):
    from app.services.mail_provider import MailMessage

    return MailMessage(
        recipient=notification.recipient_email,
        subject=notification.subject,
        text_body=notification.text_body,
        html_body=notification.html_body,
    )


def run_continuous(
    session_factory,
    provider: MailProvider,
    *,
    idle_sleep_seconds: float = IDLE_SLEEP_SECONDS,
    batch_size: int | None = None,
    max_attempts: int | None = None,
    lease_seconds: int | None = None,
    timeout_seconds: float | None = None,
    retry_base_seconds: int | None = None,
    retry_max_seconds: int | None = None,
) -> None:
    """Claim and deliver batches in a loop until ``_stop_requested`` is set.

    When a batch yields at least one notification, the loop immediately tries
    again (draining pending work). When a batch is empty, it sleeps
    ``idle_sleep_seconds`` before the next claim attempt.
    """
    global _stop_requested
    _stop_requested = False
    signal.signal(signal.SIGTERM, _request_stop)
    signal.signal(signal.SIGINT, _request_stop)

    logger.info("email worker started (continuous mode)")
    while not _stop_requested:
        summary = run_once(
            session_factory,
            provider,
            batch_size=batch_size,
            max_attempts=max_attempts,
            lease_seconds=lease_seconds,
            timeout_seconds=timeout_seconds,
            retry_base_seconds=retry_base_seconds,
            retry_max_seconds=retry_max_seconds,
        )
        if summary.claimed > 0:
            logger.info(
                "email worker batch claimed=%s sent=%s retryable=%s permanently_failed=%s lease_lost=%s",
                summary.claimed, summary.sent, summary.retryable,
                summary.permanently_failed, summary.lease_lost,
            )
            continue
        if not _stop_requested:
            time.sleep(idle_sleep_seconds)
    logger.info("email worker stopped")


def main(*, continuous: bool | None = None) -> int:
    """Deliver one batch, or run continuously when requested.

    Continuous mode is enabled by the ``EMAIL_WORKER_CONTINUOUS`` environment
    variable or the ``continuous`` argument.
    """
    if continuous is None:
        continuous = (
            str(getattr(settings, "email_worker_continuous", "")).strip().lower()
            == "true"
        )
    try:
        provider = create_mail_provider(settings.email_provider)
    except Exception as exc:
        # Fail before claiming records when no real adapter is configured.
        logger.error("email worker not started error_class=%s", type(exc).__name__)
        return 2
    if continuous:
        run_continuous(SessionLocal, provider)
        return 0
    summary = run_once(SessionLocal, provider)
    logger.info(
        "email worker batch complete claimed=%s sent=%s retryable=%s permanently_failed=%s lease_lost=%s",
        summary.claimed, summary.sent, summary.retryable,
        summary.permanently_failed, summary.lease_lost,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
