"""Route-function coverage without the known hanging TestClient lifespan."""

import hashlib
from uuid import uuid4

import pytest
from fastapi import Request
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

import app.models  # noqa: F401 -- register all metadata and FK targets
from app.api.routes import auth as auth_routes
from app.config import settings
from app.core.exceptions import APIError
from app.database import Base
from app.models import EmailNotificationOutbox, User
from app.schemas.auth import (
    EmailVerificationRequest,
    LoginRequest,
    RegisterRequest,
    VerificationResendRequest,
)
from app.services.email_verification import verification_token_for_event


@pytest.fixture
def route_sessions(tmp_path):
    engine = create_engine(f"sqlite:///{tmp_path / 'auth-routes.db'}")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    try:
        yield factory
    finally:
        engine.dispose()


def _request(ip="192.0.2.15"):
    return Request({"type": "http", "client": (ip, 12345), "headers": [], "query_string": b""})


def test_registration_route_returns_no_session_and_login_requires_verification(route_sessions):
    email = f"route-{uuid4().hex}@example.com"
    with route_sessions() as db:
        response = auth_routes.register(
            RegisterRequest(email=email, password="secure-password", full_name="Route Student"), db
        )
        assert response.verification_required is True
        assert not hasattr(response, "access_token")
        with pytest.raises(APIError) as error:
            auth_routes.login(
                LoginRequest(email=email, password="secure-password"), _request(), db
            )
        assert error.value.status_code == 403
        assert error.value.detail["error_code"] == "EMAIL_NOT_VERIFIED"
        event = db.scalar(select(EmailNotificationOutbox).where(
            EmailNotificationOutbox.recipient_email == email
        ))
        token = verification_token_for_event(event.event_key)
        result = auth_routes.verify_email(EmailVerificationRequest(token=token), db)
        assert "verified" in result.message.lower()
        session = auth_routes.login(
            LoginRequest(email=email, password="secure-password"), _request(), db
        )
        assert session.access_token


def test_verification_route_rejects_replay_and_resend_response_is_uniform(route_sessions):
    email = f"route-resend-{uuid4().hex}@example.com"
    with route_sessions() as db:
        auth_routes.register(
            RegisterRequest(email=email, password="secure-password", full_name="Route Resend"), db
        )
        event = db.scalar(select(EmailNotificationOutbox).where(
            EmailNotificationOutbox.recipient_email == email
        ))
        token = verification_token_for_event(event.event_key)
        payload = EmailVerificationRequest(token=token)
        auth_routes.verify_email(payload, db)
        with pytest.raises(APIError) as error:
            auth_routes.verify_email(payload, db)
        assert error.value.detail["error_code"] == "VERIFICATION_TOKEN_INVALID"

        auth_routes.verification_ip_limiter.clear()
        auth_routes.verification_account_limiter.clear()
        known = auth_routes.resend_verification(
            VerificationResendRequest(email=email), _request("192.0.2.20"), db
        )
        unknown = auth_routes.resend_verification(
            VerificationResendRequest(email=f"absent-{uuid4().hex}@example.com"),
            _request("192.0.2.21"), db,
        )
        assert known.message == unknown.message
        assert db.scalar(select(User).where(User.email == email)).email_verified_at is not None


def test_resend_rate_limit_is_account_and_ip_scoped_with_same_response(route_sessions):
    email = f"throttle-{uuid4().hex}@example.com"
    ip = f"198.51.100.{(uuid4().int % 200) + 1}"
    auth_routes.verification_ip_limiter.clear()
    auth_routes.verification_account_limiter.clear()
    with route_sessions() as db:
        auth_routes.register(
            RegisterRequest(email=email, password="secure-password", full_name="Throttle Route"), db
        )
        request_payload = VerificationResendRequest(email=email)
        responses = [
            auth_routes.resend_verification(request_payload, _request(ip), db)
            for _ in range(settings.email_verification_rate_limit_attempts + 1)
        ]
        assert len({response.message for response in responses}) == 1
        queued_count = db.scalar(select(func.count()).select_from(EmailNotificationOutbox).where(
            EmailNotificationOutbox.recipient_email == email
        ))
        assert queued_count == 1 + settings.email_verification_rate_limit_attempts


def test_ip_throttle_does_not_allocate_account_keys(route_sessions):
    auth_routes.verification_ip_limiter.clear()
    auth_routes.verification_account_limiter.clear()
    ip = f"203.0.113.{(uuid4().int % 200) + 1}"
    for _ in range(settings.email_verification_rate_limit_attempts):
        assert auth_routes.verification_ip_limiter.check_and_record(ip) is None

    email = f"high-cardinality-{uuid4().hex}@example.com"
    account_key = hashlib.sha256(email.lower().encode("utf-8")).hexdigest()
    response = auth_routes.resend_verification(
        VerificationResendRequest(email=email), _request(ip), object()
    )

    assert response.message == auth_routes._RESEND_MESSAGE
    assert account_key not in auth_routes.verification_account_limiter._failures


def test_login_atomic_limit_keeps_failed_attempts_and_success_reset(route_sessions, monkeypatch):
    auth_routes.login_rate_limiter.clear()
    monkeypatch.setattr(auth_routes.login_rate_limiter, "attempts", 2)
    email = f"login-atomic-{uuid4().hex}@example.com"
    with route_sessions() as db:
        auth_routes.register(
            RegisterRequest(email=email, password="secure-password", full_name="Login Atomic"), db
        )
        event = db.scalar(select(EmailNotificationOutbox).where(
            EmailNotificationOutbox.recipient_email == email
        ))
        token = verification_token_for_event(event.event_key)
        auth_routes.verify_email(EmailVerificationRequest(token=token), db)

        with pytest.raises(APIError) as first:
            auth_routes.login(LoginRequest(email=email, password="wrong-password"), _request("192.0.2.41"), db)
        assert first.value.status_code == 401
        session = auth_routes.login(
            LoginRequest(email=email, password="secure-password"), _request("192.0.2.41"), db
        )
        assert session.access_token
        with pytest.raises(APIError) as after_reset:
            auth_routes.login(LoginRequest(email=email, password="wrong-password"), _request("192.0.2.41"), db)
        assert after_reset.value.status_code == 401


def test_account_throttle_applies_across_ips_without_changing_public_response(route_sessions):
    auth_routes.verification_ip_limiter.clear()
    auth_routes.verification_account_limiter.clear()
    email = f"account-throttle-{uuid4().hex}@example.com"
    payload = VerificationResendRequest(email=email)
    responses = []
    with route_sessions() as db:
        for attempt in range(settings.email_verification_rate_limit_attempts + 1):
            responses.append(auth_routes.resend_verification(
                payload,
                _request(f"198.51.100.{attempt + 1}"),
                db,
            ))
        other = auth_routes.resend_verification(
            VerificationResendRequest(email=f"other-{uuid4().hex}@example.com"),
            _request("198.51.100.20"),
            db,
        )

    assert {response.message for response in responses} == {auth_routes._RESEND_MESSAGE}
    assert other.message == auth_routes._RESEND_MESSAGE
