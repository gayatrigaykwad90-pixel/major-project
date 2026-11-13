"""Authentication and single-use email verification workflows."""

import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.core.security import create_access_token, hash_password, verify_password
from app.models.email_delivery import EmailNotificationOutbox, EmailVerificationToken
from app.models.student import StudentProfile
from app.models.user import User
from app.services.email_verification import token_digest, verification_token_for_event
from app.services.notification_outbox import enqueue_email

VERIFICATION_SUBJECT = "Verify your EduGraph email"


def _verification_message(db: Session, user: User, now: datetime) -> None:
    """Persist a fresh token digest and its mail event in the caller's transaction."""
    db.execute(
        update(EmailNotificationOutbox)
        .where(
            EmailNotificationOutbox.recipient_user_id == user.id,
            EmailNotificationOutbox.notification_type == "email_verification",
            EmailNotificationOutbox.state.in_(("pending", "retryable")),
        )
        .values(
            state="cancelled",
            next_attempt_at=None,
            last_error="SupersededVerificationLink",
            updated_at=now,
        )
    )
    event_key = f"email-verification:{secrets.token_urlsafe(32)}"
    digest = token_digest(verification_token_for_event(event_key))
    db.execute(
        update(EmailVerificationToken)
        .where(
            EmailVerificationToken.user_id == user.id,
            EmailVerificationToken.consumed_at.is_(None),
        )
        .values(consumed_at=now)
    )
    db.add(EmailVerificationToken(
        user_id=user.id,
        token_hash=digest,
        expires_at=now + timedelta(minutes=settings.email_verification_token_minutes),
    ))
    enqueue_email(
        db,
        event_key=event_key,
        notification_type="email_verification",
        recipient_user_id=user.id,
        recipient_email=user.email,
        subject=VERIFICATION_SUBJECT,
        text_body=(
            "Verify your EduGraph email by opening this link:\n"
            "{{verification_link}}\n\nThis link expires in "
            f"{settings.email_verification_token_minutes} minutes."
        ),
    )


def register(db: Session, email: str, password: str, full_name: str) -> User:
    """Create a student and queue verification mail atomically; issue no session."""
    normalized_email = email.strip().lower()
    if db.scalar(select(User).where(User.email == normalized_email)):
        raise ValueError("EMAIL_EXISTS")
    user = User(
        email=normalized_email,
        password_hash=hash_password(password),
        full_name=full_name.strip(),
        role="student",
    )
    try:
        db.add(user)
        db.flush()
        db.add(StudentProfile(user_id=user.id))
        _verification_message(db, user, datetime.now(timezone.utc))
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ValueError("EMAIL_EXISTS") from exc
    except Exception:
        db.rollback()
        raise
    db.refresh(user)
    return user


def register_teacher(db: Session, email: str, password: str, full_name: str) -> User:
    """Create a pending teacher and queue verification without issuing a session."""
    normalized_email = email.strip().lower()
    if db.scalar(select(User).where(User.email == normalized_email)):
        raise ValueError("EMAIL_EXISTS")
    user = User(
        email=normalized_email,
        password_hash=hash_password(password),
        full_name=full_name.strip(),
        role="teacher",
        approval_status="pending",
    )
    try:
        db.add(user)
        db.flush()
        _verification_message(db, user, datetime.now(timezone.utc))
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise ValueError("EMAIL_EXISTS") from exc
    except Exception:
        db.rollback()
        raise
    db.refresh(user)
    return user


def login(db: Session, email: str, password: str) -> User | None:
    user = db.scalar(select(User).where(User.email == email.strip().lower()))
    return user if user and verify_password(password, user.password_hash) else None


def verify_email(db: Session, raw_token: str) -> bool:
    """Consume a live token once and persist verification in the same transaction."""
    now = datetime.now(timezone.utc)
    try:
        user_id = db.execute(
            update(EmailVerificationToken)
            .where(
                EmailVerificationToken.token_hash == token_digest(raw_token),
                EmailVerificationToken.consumed_at.is_(None),
                EmailVerificationToken.expires_at > now,
            )
            .values(consumed_at=now)
            .returning(EmailVerificationToken.user_id)
        ).scalar_one_or_none()
        if user_id is None:
            db.rollback()
            return False
        result = db.execute(
            update(User)
            .where(User.id == user_id, User.role.in_(("student", "teacher")))
            .values(email_verified_at=now)
        )
        if result.rowcount != 1:
            db.rollback()
            return False
        db.execute(
            update(EmailNotificationOutbox)
            .where(
                EmailNotificationOutbox.recipient_user_id == user_id,
                EmailNotificationOutbox.notification_type == "email_verification",
                EmailNotificationOutbox.state.in_(("pending", "retryable")),
            )
            .values(
                state="cancelled",
                next_attempt_at=None,
                last_error="VerificationCompleted",
                updated_at=now,
            )
        )
        db.commit()
        return True
    except Exception:
        db.rollback()
        raise


def resend_verification(db: Session, email: str) -> None:
    """Queue a replacement link for an unverified student; caller sees no account signal."""
    user = db.scalar(
        select(User)
        .where(User.email == email.strip().lower())
        .with_for_update()
    )
    if not user or user.role not in {"student", "teacher"} or user.email_verified_at is not None:
        return
    now = datetime.now(timezone.utc)
    try:
        _verification_message(db, user, now)
        db.commit()
    except IntegrityError:
        # Concurrent resend calls can race on databases without row-level
        # SELECT FOR UPDATE. The partial unique index still permits only one
        # unconsumed token, and the losing transaction is discarded.
        db.rollback()


def access_token_for(user: User) -> str:
    return create_access_token(str(user.id), user.role)
