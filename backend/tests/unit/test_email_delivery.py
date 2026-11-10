from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from threading import Barrier

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.config import Settings, settings
from app.models.email_delivery import EmailNotificationOutbox, EmailVerificationToken
from app.models.user import User
from app.services.mail_provider import (
    FakeMailProvider,
    MailProviderNotConfigured,
    PermanentMailError,
    TransientMailError,
    create_mail_provider,
)
from app.services.notification_outbox import (
    claim_notifications,
    enqueue_email,
    mark_sent,
)
from app.services.notification_worker import run_once


@pytest.fixture
def isolated_sessions(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'email-test.db'}",
        connect_args={"check_same_thread": False, "timeout": 10},
    )
    User.__table__.create(engine)
    EmailVerificationToken.__table__.create(engine)
    EmailNotificationOutbox.__table__.create(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    try:
        yield factory
    finally:
        engine.dispose()


def queue_email(factory, *, event_key="student-result:attempt-42", recipient="s@example.test"):
    with factory.begin() as db:
        return enqueue_email(
            db,
            event_key=event_key,
            notification_type="student_assessment_result",
            recipient_email=recipient,
            subject="Assessment result",
            text_body="Your result is ready: https://example.test/results/42",
            recipient_user_id=None,
        )


def load_outbox(factory, event_key="student-result:attempt-42"):
    with factory() as db:
        return db.scalar(select(EmailNotificationOutbox).where(
            EmailNotificationOutbox.event_key == event_key
        ))


def test_successful_send_marks_outbox_sent_and_passes_timeout_and_idempotency(isolated_sessions):
    queue_email(isolated_sessions)
    provider = FakeMailProvider()
    now = datetime(2026, 10, 23, tzinfo=timezone.utc)

    summary = run_once(
        isolated_sessions, provider, now=now, timeout_seconds=4,
        batch_size=5, max_attempts=3, lease_seconds=20,
    )

    row = load_outbox(isolated_sessions)
    assert summary.claimed == summary.sent == 1
    assert row.state == "sent" and row.attempt_count == 1
    assert row.sent_at == now.replace(tzinfo=None)  # SQLite drops tzinfo on read.
    assert provider.messages[0].recipient == "s@example.test"
    assert provider.messages[0].subject == "Assessment result"
    assert provider.idempotency_keys == ["student-result:attempt-42"]
    assert provider.timeouts == [4]


def test_timeout_must_be_shorter_than_lease_before_claim(isolated_sessions):
    queue_email(isolated_sessions)
    with pytest.raises(ValueError, match="shorter than the worker lease"):
        run_once(isolated_sessions, FakeMailProvider(), timeout_seconds=20, lease_seconds=20)
    row = load_outbox(isolated_sessions)
    assert row.state == "pending"
    assert row.attempt_count == 0


def test_transient_failure_is_scheduled_without_storing_or_logging_sensitive_text(
    isolated_sessions, caplog
):
    queue_email(isolated_sessions)
    provider = FakeMailProvider([TransientMailError("password=top-secret recipient=s@example.test")])
    now = datetime(2026, 10, 23, tzinfo=timezone.utc)

    summary = run_once(
        isolated_sessions, provider, now=now, max_attempts=3,
        retry_base_seconds=10, retry_max_seconds=60,
    )

    row = load_outbox(isolated_sessions)
    assert summary.retryable == 1
    assert row.state == "retryable"
    assert row.next_attempt_at == (now + timedelta(seconds=10)).replace(tzinfo=None)
    assert row.last_error == "TransientMailError"
    assert "top-secret" not in row.last_error
    assert "top-secret" not in caplog.text
    assert "s@example.test" not in caplog.text
    assert "Your result is ready" not in caplog.text


def test_permanent_failure_is_not_retried(isolated_sessions):
    queue_email(isolated_sessions)
    provider = FakeMailProvider([PermanentMailError("rejected with auth credential abc")])

    summary = run_once(isolated_sessions, provider, max_attempts=4)

    row = load_outbox(isolated_sessions)
    assert summary.permanently_failed == 1
    assert row.state == "permanently_failed"
    assert row.next_attempt_at is None
    assert row.last_error == "PermanentMailError"


def test_unclassified_provider_exception_is_retryable_and_does_not_leak_text(
    isolated_sessions, caplog
):
    queue_email(isolated_sessions)
    provider = FakeMailProvider([RuntimeError("authorization: secret-value")])

    summary = run_once(isolated_sessions, provider)

    row = load_outbox(isolated_sessions)
    assert summary.retryable == 1
    assert row.state == "retryable"
    assert row.last_error == "RuntimeError"
    assert "secret-value" not in caplog.text


def test_retry_waits_until_due_and_exhaustion_becomes_permanent(isolated_sessions):
    queue_email(isolated_sessions)
    provider = FakeMailProvider([
        TransientMailError("temporary failure"),
        TransientMailError("temporary failure again"),
        TransientMailError("temporary failure for the final time"),
    ])
    start = datetime(2026, 10, 23, tzinfo=timezone.utc)
    first = run_once(
        isolated_sessions, provider, now=start, max_attempts=3,
        retry_base_seconds=7, retry_max_seconds=30,
    )
    not_due = run_once(
        isolated_sessions, provider, now=start + timedelta(seconds=6), max_attempts=3,
    )
    second = run_once(
        isolated_sessions, provider, now=start + timedelta(seconds=7), max_attempts=3,
        retry_base_seconds=7, retry_max_seconds=10,
    )
    row_after_second = load_outbox(isolated_sessions)
    not_due_again = run_once(
        isolated_sessions, provider, now=start + timedelta(seconds=16), max_attempts=3,
    )
    third = run_once(
        isolated_sessions, provider, now=start + timedelta(seconds=17), max_attempts=3,
        retry_base_seconds=7, retry_max_seconds=10,
    )

    row = load_outbox(isolated_sessions)
    assert first.retryable == 1
    assert not_due.claimed == 0
    assert second.retryable == 1
    assert row_after_second.next_attempt_at == (start + timedelta(seconds=17)).replace(tzinfo=None)
    assert not_due_again.claimed == 0
    assert third.permanently_failed == 1
    assert row.attempt_count == 3
    assert row.state == "permanently_failed"


def test_cancelled_verification_event_is_not_claimed(isolated_sessions):
    queue_email(isolated_sessions, event_key="email-verification:cancelled-event")
    with isolated_sessions.begin() as db:
        row = db.scalar(select(EmailNotificationOutbox))
        row.notification_type = "email_verification"
        row.state = "cancelled"
        row.last_error = "SupersededVerificationLink"
    summary = run_once(isolated_sessions, FakeMailProvider())
    assert summary.claimed == 0
    row = load_outbox(isolated_sessions, "email-verification:cancelled-event")
    assert row.state == "cancelled"


def test_duplicate_event_key_is_rejected_by_database_constraint(isolated_sessions):
    queue_email(isolated_sessions)
    with isolated_sessions() as db:
        with pytest.raises(IntegrityError):
            enqueue_email(
                db,
                event_key="student-result:attempt-42",
                notification_type="student_assessment_result",
                recipient_email="other@example.test",
                subject="Duplicate",
                text_body="Should not persist twice",
            )


def test_two_concurrent_sqlite_workers_never_receive_the_same_claim(isolated_sessions):
    event_keys = [f"login:{index}" for index in range(12)]
    for event_key in event_keys:
        queue_email(isolated_sessions, event_key=event_key)
    barrier = Barrier(2)

    def claim():
        barrier.wait(timeout=5)
        return claim_notifications(
            isolated_sessions, batch_size=8, max_attempts=4,
            lease_seconds=30,
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        first, second = list(pool.map(lambda _index: claim(), range(2)))

    first_keys = {item.event_key for item in first}
    second_keys = {item.event_key for item in second}
    assert first_keys.isdisjoint(second_keys)
    assert first_keys | second_keys == set(event_keys)
    assert len(first) + len(second) == 12


def test_expired_worker_lease_can_be_reclaimed_but_stale_claim_cannot_finish(isolated_sessions):
    queue_email(isolated_sessions)
    first = claim_notifications(
        isolated_sessions, batch_size=1, max_attempts=3, lease_seconds=5,
        now=datetime(2026, 10, 23, tzinfo=timezone.utc),
    )[0]
    second = claim_notifications(
        isolated_sessions, batch_size=1, max_attempts=3, lease_seconds=5,
        now=datetime(2026, 10, 23, 0, 0, 6, tzinfo=timezone.utc),
    )[0]
    assert second.attempt_count == first.attempt_count + 1
    assert second.lease_token != first.lease_token
    assert not mark_sent(isolated_sessions, first)

    provider = FakeMailProvider()
    summary = run_once(isolated_sessions, provider, batch_size=1, max_attempts=3,
                       lease_seconds=5,
                       timeout_seconds=1,
                       now=datetime(2026, 10, 23, 0, 0, 7, tzinfo=timezone.utc))
    assert summary.claimed == 0  # second claim still holds the unexpired lease
    with isolated_sessions() as db:
        row = db.scalar(select(EmailNotificationOutbox))
        assert row.state == "sending"
        assert row.lease_token == second.lease_token


def test_verification_token_persists_digest_not_plaintext(isolated_sessions):
    raw_token = "one-time-secret-token"
    digest = sha256(raw_token.encode()).hexdigest()
    with isolated_sessions.begin() as db:
        user = User(email="verify@example.test", password_hash="unused", full_name="Verify")
        db.add(user)
        db.flush()
        db.add(EmailVerificationToken(
            user_id=user.id,
            token_hash=digest,
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        ))
    with isolated_sessions() as db:
        token = db.scalar(select(EmailVerificationToken))
        assert token.token_hash == digest
        assert raw_token not in token.token_hash
        assert token.consumed_at is None


def test_verification_link_is_materialized_only_for_worker_send(isolated_sessions):
    from app.config import settings
    from app.services.email_verification import token_digest, verification_token_for_event

    event_key = "email-verification:private-random-event-nonce"
    raw_token = verification_token_for_event(event_key)
    with isolated_sessions.begin() as db:
        user = User(email="worker-verify@example.test", password_hash="unused", full_name="Worker Verify")
        db.add(user)
        db.flush()
        db.add(EmailVerificationToken(
            user_id=user.id,
            token_hash=token_digest(raw_token),
            expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        ))
        db.add(EmailNotificationOutbox(
            event_key=event_key,
            notification_type="email_verification",
            recipient_user_id=user.id,
            recipient_email=user.email,
            subject="Verify",
            text_body="Open {{verification_link}}",
        ))

    provider = FakeMailProvider()
    result = run_once(isolated_sessions, provider)
    assert result.sent == 1
    assert len(provider.messages) == 1
    assert raw_token in provider.messages[0].text_body
    assert f"{settings.email_verification_base_url}/#/verify-email?token=" in provider.messages[0].text_body
    with isolated_sessions() as db:
        outbox = db.scalar(select(EmailNotificationOutbox).where(
            EmailNotificationOutbox.event_key == event_key
        ))
        token = db.scalar(select(EmailVerificationToken).where(
            EmailVerificationToken.token_hash == token_digest(raw_token)
        ))
        assert raw_token not in outbox.text_body
        assert token.token_hash == token_digest(raw_token)


def test_unconfigured_provider_fails_before_worker_can_claim_mail():
    with pytest.raises(MailProviderNotConfigured):
        create_mail_provider("unconfigured")
    assert isinstance(create_mail_provider("fake"), FakeMailProvider)


def test_fake_provider_is_rejected_in_production(monkeypatch):
    monkeypatch.setattr(settings, "app_env", "production")
    with pytest.raises(ValueError, match="not permitted in production"):
        create_mail_provider("fake")


def test_direct_worker_call_also_rejects_fake_provider_in_production(isolated_sessions, monkeypatch):
    queue_email(isolated_sessions)
    monkeypatch.setattr(settings, "app_env", "production")
    with pytest.raises(ValueError, match="not permitted in production"):
        run_once(isolated_sessions, FakeMailProvider())
    row = load_outbox(isolated_sessions)
    assert row.state == "pending"
    assert row.attempt_count == 0


def test_settings_reject_unknown_provider_and_unsafe_timeout_relationship():
    with pytest.raises(ValueError, match="EMAIL_PROVIDER must be one of"):
        Settings(app_env="test", email_provider="unknown-vendor")
    with pytest.raises(ValueError, match="EMAIL_TIMEOUT_SECONDS must be shorter"):
        Settings(
            app_env="test",
            email_timeout_seconds=30,
            email_worker_lease_seconds=30,
        )
    with pytest.raises(ValueError, match="only allowed outside production"):
        Settings(
            app_env="production",
            email_provider="fake",
            email_verification_base_url="https://app.example.test",
        )


def test_unconfigured_worker_stops_without_claiming_rows(isolated_sessions, monkeypatch):
    from app.services import notification_worker

    def unexpected_claim(*args, **kwargs):  # pragma: no cover - failure sentinel
        pytest.fail("worker claimed queued mail without a configured provider")

    queue_email(isolated_sessions)
    monkeypatch.setattr(settings, "email_provider", "unconfigured")
    monkeypatch.setattr(notification_worker, "run_once", unexpected_claim)
    assert notification_worker.main() == 2
    row = load_outbox(isolated_sessions)
    assert row.state == "pending"
    assert row.attempt_count == 0
