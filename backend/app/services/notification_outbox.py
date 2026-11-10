"""Database operations for durable and concurrency-safe email delivery."""

import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import and_, or_, select, update
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.models.email_delivery import EmailNotificationOutbox


@dataclass(frozen=True, slots=True)
class ClaimedNotification:
    id: int
    event_key: str
    notification_type: str
    recipient_email: str
    subject: str
    text_body: str
    html_body: str | None
    attempt_count: int
    lease_token: str


def enqueue_email(
    db: Session,
    *,
    event_key: str,
    notification_type: str,
    recipient_email: str,
    subject: str,
    text_body: str,
    html_body: str | None = None,
    recipient_user_id: int | None = None,
) -> EmailNotificationOutbox:
    """Add an event to the caller's transaction; caller owns commit/rollback.

    Reusing an event key violates a database unique constraint intentionally;
    callers must define a stable key per business event and handle duplicates.
    """
    row = EmailNotificationOutbox(
        event_key=event_key,
        notification_type=notification_type,
        recipient_user_id=recipient_user_id,
        recipient_email=recipient_email,
        subject=subject,
        text_body=text_body,
        html_body=html_body,
        state="pending",
        attempt_count=0,
    )
    db.add(row)
    db.flush()
    return row


def _claim_predicate(now: datetime, max_attempts: int):
    return and_(
        EmailNotificationOutbox.attempt_count < max_attempts,
        or_(
            and_(
                EmailNotificationOutbox.state.in_(("pending", "retryable")),
                or_(EmailNotificationOutbox.next_attempt_at.is_(None),
                    EmailNotificationOutbox.next_attempt_at <= now),
            ),
            and_(EmailNotificationOutbox.state == "sending",
                 EmailNotificationOutbox.lease_expires_at <= now),
        ),
    )


def _safe_error_code(error: Exception) -> str:
    """Keep exception text (which may contain secrets or message data) out of DB/logs."""
    error_type = re.sub(r"[^A-Za-z0-9_.-]", "_", type(error).__name__)[:80]
    return error_type or "ProviderError"


def claim_notifications(
    session_factory,
    *,
    batch_size: int,
    max_attempts: int,
    lease_seconds: int,
    now: datetime | None = None,
) -> list[ClaimedNotification]:
    """Atomically transition due rows to ``sending`` and return their payloads.

    The conditional UPDATE is the claim primitive: concurrent PostgreSQL
    updates re-check the state predicate after row-lock waits. SQLite has no
    row-level ``FOR UPDATE``; its serialized writer plus the same conditional
    state transition prevents a row being returned by two successful claims.
    SQLite busy/locked races return an empty batch for the next worker run.
    """
    if batch_size < 1 or max_attempts < 1 or lease_seconds < 1:
        raise ValueError("batch_size, max_attempts and lease_seconds must be positive")
    current = now or datetime.now(timezone.utc)
    lease_token = str(uuid4())
    db: Session = session_factory()
    try:
        # Recover exhausted workers that died after claiming. Their attempts
        # have already been counted; do not dispatch them again indefinitely.
        db.execute(
            update(EmailNotificationOutbox)
            .where(
                EmailNotificationOutbox.state == "sending",
                EmailNotificationOutbox.lease_expires_at <= current,
                EmailNotificationOutbox.attempt_count >= max_attempts,
            )
            .values(
                state="permanently_failed",
                lease_expires_at=None,
                lease_token=None,
                last_error="WorkerLeaseExpired",
                updated_at=current,
            )
        )
        eligible = _claim_predicate(current, max_attempts)
        candidates = (
            select(EmailNotificationOutbox.id)
            .where(eligible)
            .order_by(EmailNotificationOutbox.created_at, EmailNotificationOutbox.id)
            .limit(batch_size)
        )
        result = db.execute(
            update(EmailNotificationOutbox)
            .where(EmailNotificationOutbox.id.in_(candidates), eligible)
            .values(
                state="sending",
                attempt_count=EmailNotificationOutbox.attempt_count + 1,
                next_attempt_at=None,
                lease_expires_at=current + timedelta(seconds=lease_seconds),
                lease_token=lease_token,
                last_error=None,
                updated_at=current,
            )
            .returning(
                EmailNotificationOutbox.id,
                EmailNotificationOutbox.event_key,
                EmailNotificationOutbox.notification_type,
                EmailNotificationOutbox.recipient_email,
                EmailNotificationOutbox.subject,
                EmailNotificationOutbox.text_body,
                EmailNotificationOutbox.html_body,
                EmailNotificationOutbox.attempt_count,
            )
        )
        rows = result.mappings().all()
        db.commit()
        return [ClaimedNotification(**row, lease_token=lease_token) for row in rows]
    except OperationalError as exc:
        db.rollback()
        dialect = db.get_bind().dialect.name
        if dialect == "sqlite" and any(word in str(exc).lower() for word in ("locked", "busy")):
            return []
        raise
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def _finish_claim(session_factory, notification: ClaimedNotification, **values) -> bool:
    db: Session = session_factory()
    try:
        result = db.execute(
            update(EmailNotificationOutbox)
            .where(
                EmailNotificationOutbox.id == notification.id,
                EmailNotificationOutbox.state == "sending",
                EmailNotificationOutbox.lease_token == notification.lease_token,
            )
            .values(**values)
        )
        db.commit()
        return result.rowcount == 1
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def mark_sent(session_factory, notification: ClaimedNotification,
              *, now: datetime | None = None) -> bool:
    current = now or datetime.now(timezone.utc)
    return _finish_claim(
        session_factory,
        notification,
        state="sent",
        sent_at=current,
        lease_expires_at=None,
        lease_token=None,
        last_error=None,
        updated_at=current,
    )


def mark_failed(
    session_factory,
    notification: ClaimedNotification,
    error: Exception,
    *,
    permanent: bool,
    max_attempts: int,
    retry_base_seconds: int,
    retry_max_seconds: int,
    now: datetime | None = None,
) -> str:
    """Record failure without persisting/logging the provider exception text."""
    current = now or datetime.now(timezone.utc)
    exhausted = notification.attempt_count >= max_attempts
    is_permanent = permanent or exhausted
    retry_delay = min(
        retry_base_seconds * (2 ** max(0, notification.attempt_count - 1)),
        retry_max_seconds,
    )
    state = "permanently_failed" if is_permanent else "retryable"
    error_code = _safe_error_code(error)
    values = {
        "state": state,
        "lease_expires_at": None,
        "lease_token": None,
        "last_error": error_code,
        "updated_at": current,
    }
    if is_permanent:
        values["next_attempt_at"] = None
    else:
        values["next_attempt_at"] = current + timedelta(seconds=retry_delay)
    _finish_claim(session_factory, notification, **values)
    return state
