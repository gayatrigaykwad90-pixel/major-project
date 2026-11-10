from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from app.api.routes.auth import verification_account_limiter, verification_ip_limiter
from app.database import Base, SessionLocal
from app.models import EmailNotificationOutbox, EmailVerificationToken, User
from app.services import auth_service
from app.services.email_verification import token_digest, verification_token_for_event


def _event_for_email(email: str) -> EmailNotificationOutbox:
    with SessionLocal() as db:
        return db.scalar(
            select(EmailNotificationOutbox)
            .where(
                EmailNotificationOutbox.recipient_email == email,
                EmailNotificationOutbox.notification_type == "email_verification",
            )
            .order_by(EmailNotificationOutbox.id.desc())
        )


def test_registration_requires_email_verification_before_student_access(client):
    email = f"auth-{uuid4().hex}@example.com"
    response = client.post("/api/auth/register", json={
        "email": email, "password": "secure-password", "full_name": "Test Student",
    })
    assert response.status_code == 201
    assert response.json() == {
        "message": "Account created. Check your email to verify it.",
        "verification_required": True,
    }
    assert "access_token" not in response.json()

    login = client.post("/api/auth/login", json={"email": email, "password": "secure-password"})
    assert login.status_code == 403 and login.json()["error_code"] == "EMAIL_NOT_VERIFIED"
    assert client.get("/api/profile/ping").status_code == 401

    event = _event_for_email(email)
    assert event is not None and event.state == "pending"
    token = verification_token_for_event(event.event_key)
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == email))
        stored = db.scalar(select(EmailVerificationToken).where(EmailVerificationToken.user_id == user.id))
        assert stored.token_hash == token_digest(token)
        assert token not in stored.token_hash and token not in event.text_body
        user_id = user.id

    # Old bearer tokens remain gated by the persisted verification timestamp.
    from app.core.security import create_access_token

    old_token = create_access_token(str(user_id), "student")
    blocked = client.get("/api/profile/ping", headers={"Authorization": f"Bearer {old_token}"})
    assert blocked.status_code == 403 and blocked.json()["error_code"] == "EMAIL_NOT_VERIFIED"

    verified = client.post("/api/auth/verify-email", json={"token": token})
    assert verified.status_code == 200
    assert client.post("/api/auth/verify-email", json={"token": token}).status_code == 400
    signed_in = client.post("/api/auth/login", json={"email": email, "password": "secure-password"})
    assert signed_in.status_code == 200
    assert client.get("/api/profile/ping", headers={
        "Authorization": f"Bearer {signed_in.json()['access_token']}"
    }).status_code == 200


def test_unknown_expired_and_consumed_verification_tokens_are_rejected(client):
    assert client.post("/api/auth/verify-email", json={"token": "x" * 32}).status_code == 400
    email = f"expired-{uuid4().hex}@example.com"
    assert client.post("/api/auth/register", json={
        "email": email, "password": "secure-password", "full_name": "Expired Token",
    }).status_code == 201
    event = _event_for_email(email)
    token = verification_token_for_event(event.event_key)
    with SessionLocal() as db:
        row = db.scalar(select(EmailVerificationToken).where(
            EmailVerificationToken.token_hash == token_digest(token)
        ))
        row.expires_at = datetime.now(timezone.utc) - timedelta(seconds=1)
        db.commit()
    invalid = client.post("/api/auth/verify-email", json={"token": token})
    assert invalid.status_code == 400
    assert invalid.json()["error_code"] == "VERIFICATION_TOKEN_INVALID"


def test_verification_is_single_use_under_concurrent_requests(client):
    email = f"race-{uuid4().hex}@example.com"
    assert client.post("/api/auth/register", json={
        "email": email, "password": "secure-password", "full_name": "Concurrent Verify",
    }).status_code == 201
    event = _event_for_email(email)
    token = verification_token_for_event(event.event_key)
    barrier = Barrier(2)

    def consume():
        with SessionLocal() as db:
            barrier.wait(timeout=3)
            return auth_service.verify_email(db, token)

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: consume(), range(2)))
    assert sorted(results) == [False, True]


def test_resend_invalidates_old_token_and_is_enumeration_resistant(client):
    verification_ip_limiter.clear()
    verification_account_limiter.clear()
    email = f"resend-{uuid4().hex}@example.com"
    assert client.post("/api/auth/register", json={
        "email": email, "password": "secure-password", "full_name": "Resend",
    }).status_code == 201
    first_event = _event_for_email(email)
    old_token = verification_token_for_event(first_event.event_key)

    known = client.post("/api/auth/resend-verification", json={"email": email})
    unknown = client.post("/api/auth/resend-verification", json={"email": f"missing-{uuid4().hex}@example.com"})
    assert known.status_code == unknown.status_code == 202
    assert known.json() == unknown.json()
    latest = _event_for_email(email)
    assert latest.event_key != first_event.event_key
    new_token = verification_token_for_event(latest.event_key)
    assert client.post("/api/auth/verify-email", json={"token": old_token}).status_code == 400
    assert client.post("/api/auth/verify-email", json={"token": new_token}).status_code == 200

    repeated = client.post("/api/auth/resend-verification", json={"email": email})
    assert repeated.status_code == 202 and repeated.json() == known.json()


def test_resend_throttle_keeps_public_response_uniform(client):
    verification_ip_limiter.clear()
    verification_account_limiter.clear()
    email = f"throttle-verify-{uuid4().hex}@example.com"
    assert client.post("/api/auth/register", json={
        "email": email, "password": "secure-password", "full_name": "Throttle Verify",
    }).status_code == 201
    for _ in range(4):
        response = client.post("/api/auth/resend-verification", json={"email": email})
        assert response.status_code == 202
        assert response.json()["message"] == "If this account needs verification, an email will be sent shortly."
    with SessionLocal() as db:
        count = db.scalar(select(func.count()).select_from(EmailNotificationOutbox).where(
            EmailNotificationOutbox.recipient_email == email,
            EmailNotificationOutbox.notification_type == "email_verification",
        ))
        assert count == 4  # initial signup + three allowed resends; fourth resend is throttled
        assert db.scalar(select(User).where(User.email == email)).email_verified_at is None


def test_registration_rolls_back_user_profile_token_and_outbox_when_enqueue_fails(monkeypatch, tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'auth-rollback.db'}")
    Base.metadata.create_all(engine)
    isolated_sessions = sessionmaker(bind=engine, expire_on_commit=False)
    email = f"rollback-{uuid4().hex}@example.com"

    def fail_enqueue(*_args, **_kwargs):
        raise RuntimeError("simulated enqueue failure")

    monkeypatch.setattr(auth_service, "enqueue_email", fail_enqueue)
    with isolated_sessions() as db:
        with pytest.raises(RuntimeError, match="simulated enqueue failure"):
            auth_service.register(db, email, "secure-password", "Rollback")
    with isolated_sessions() as db:
        assert db.scalar(select(User).where(User.email == email)) is None
    engine.dispose()


def test_duplicate_registration_uses_error_envelope(client):
    email = f"duplicate-{uuid4().hex}@example.com"
    payload = {"email": email, "password": "secure-password", "full_name": "Test Student"}
    assert client.post("/api/auth/register", json=payload).status_code == 201
    duplicate = client.post("/api/auth/register", json=payload)
    assert duplicate.status_code == 409
    assert duplicate.json()["error_code"] == "EMAIL_EXISTS"


@pytest.mark.parametrize("account_fixture", ["teacher", "admin"])
def test_unverified_staff_roles_remain_usable(client, request, account_fixture):
    account = request.getfixturevalue(account_fixture)
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == account["email"]))
        user.email_verified_at = None
        db.commit()
    signed_in = client.post("/api/auth/login", json={
        "email": account["email"], "password": "secure-password",
    })
    assert signed_in.status_code == 200
    me = client.get("/api/auth/me", headers={
        "Authorization": f"Bearer {signed_in.json()['access_token']}"
    })
    assert me.status_code == 200
    assert me.json()["role"] in {"teacher", "placement_admin"}
