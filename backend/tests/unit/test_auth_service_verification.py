"""Isolated service/dependency coverage for email verification state."""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401 -- register all SQLAlchemy tables and FK targets
from app.core.exceptions import APIError
from app.core.security import create_access_token
from app.database import Base
from app.dependencies import get_current_user
from app.models import EmailNotificationOutbox, EmailVerificationToken, StudentProfile, User
from app.services.auth_service import register, resend_verification, verify_email
from app.services.email_verification import token_digest, verification_token_for_event


@pytest.fixture
def isolated_sessions(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'verification.db'}",
        connect_args={"check_same_thread": False, "timeout": 15},
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    try:
        yield factory
    finally:
        engine.dispose()


def _latest_verification_event(db, email):
    return db.scalar(
        select(EmailNotificationOutbox)
        .where(
            EmailNotificationOutbox.recipient_email == email,
            EmailNotificationOutbox.notification_type == "email_verification",
        )
        .order_by(EmailNotificationOutbox.id.desc())
    )


def test_registration_persists_only_digest_and_outbox_in_one_transaction(isolated_sessions):
    email = f"student-{uuid4().hex}@example.test"
    with isolated_sessions() as db:
        user = register(db, email, "secure-password", "New Student")
        user_id = user.id

    with isolated_sessions() as db:
        user = db.get(User, user_id)
        profile = db.scalar(select(StudentProfile).where(StudentProfile.user_id == user_id))
        token_row = db.scalar(select(EmailVerificationToken).where(
            EmailVerificationToken.user_id == user_id
        ))
        event = _latest_verification_event(db, email)
        assert user.email_verified_at is None
        assert profile is not None
        assert token_row is not None and event is not None
        token = verification_token_for_event(event.event_key)
        assert token_row.token_hash == token_digest(token)
        assert token not in token_row.token_hash
        assert token not in event.text_body
        assert "{{verification_link}}" in event.text_body


def test_verification_token_is_single_use_across_concurrent_sessions(isolated_sessions):
    email = f"race-{uuid4().hex}@example.test"
    with isolated_sessions() as db:
        user = register(db, email, "secure-password", "Race Student")
        user_id = user.id
    with isolated_sessions() as db:
        event = _latest_verification_event(db, email)
        token = verification_token_for_event(event.event_key)

    barrier = Barrier(2)

    def consume():
        with isolated_sessions() as db:
            barrier.wait(timeout=3)
            return verify_email(db, token)

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(lambda _: consume(), range(2)))
    assert sorted(outcomes) == [False, True]
    with isolated_sessions() as db:
        user = db.get(User, user_id)
        token_row = db.scalar(select(EmailVerificationToken).where(
            EmailVerificationToken.user_id == user_id
        ))
        assert user.email_verified_at is not None
        assert token_row.consumed_at is not None


def test_expired_token_is_rejected_and_resend_replaces_unconsumed_token(isolated_sessions):
    email = f"resend-{uuid4().hex}@example.test"
    with isolated_sessions() as db:
        user = register(db, email, "secure-password", "Resend Student")
        user_id = user.id
        first_event = _latest_verification_event(db, email)
        old_token = verification_token_for_event(first_event.event_key)
        old_row = db.scalar(select(EmailVerificationToken).where(
            EmailVerificationToken.user_id == user_id
        ))
        old_row.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db.commit()
        assert verify_email(db, old_token) is False

    with isolated_sessions() as db:
        resend_verification(db, email)
        events = db.scalars(select(EmailNotificationOutbox).where(
            EmailNotificationOutbox.recipient_email == email,
            EmailNotificationOutbox.notification_type == "email_verification",
        ).order_by(EmailNotificationOutbox.id)).all()
        tokens = db.scalars(select(EmailVerificationToken).where(
            EmailVerificationToken.user_id == user_id
        )).all()
        assert len(events) == 2
        assert len([row for row in tokens if row.consumed_at is None]) == 1
        assert events[0].state == "cancelled"
        assert events[0].last_error == "SupersededVerificationLink"
        assert events[1].state == "pending"
        assert verify_email(db, old_token) is False
        new_token = verification_token_for_event(events[-1].event_key)
        assert verify_email(db, new_token) is True
        db.refresh(events[-1])
        assert events[-1].state == "cancelled"
        assert events[-1].last_error == "VerificationCompleted"


def test_unverified_placement_admin_is_not_blocked_by_student_gate(isolated_sessions):
    with isolated_sessions() as db:
        user = User(
            email=f"placement-admin-{uuid4().hex}@example.test",
            password_hash="unused",
            full_name="Staff User",
            role="placement_admin",
        )
        db.add(user)
        db.flush()
        identity = get_current_user(create_access_token(str(user.id), "placement_admin"), db)
        assert identity.role == "placement_admin"


def test_unverified_teacher_is_blocked_from_teacher_features(isolated_sessions):
    with isolated_sessions() as db:
        user = User(
            email=f"teacher-{uuid4().hex}@example.test",
            password_hash="unused",
            full_name="Staff User",
            role="teacher",
        )
        db.add(user)
        db.flush()
        with pytest.raises(APIError) as error:
            get_current_user(create_access_token(str(user.id), "teacher"), db)
        assert error.value.status_code == 403
        assert error.value.detail["error_code"] == "EMAIL_NOT_VERIFIED"


def test_unverified_student_jwt_is_rejected_by_current_user_dependency(isolated_sessions):
    with isolated_sessions() as db:
        user = User(
            email=f"unverified-{uuid4().hex}@example.test",
            password_hash="unused",
            full_name="Unverified Student",
            role="student",
        )
        db.add(user)
        db.flush()
        with pytest.raises(APIError) as error:
            get_current_user(create_access_token(str(user.id), "student"), db)
        assert error.value.status_code == 403
        assert error.value.detail["error_code"] == "EMAIL_NOT_VERIFIED"
