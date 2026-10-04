"""Expired JWTs must be rejected with 401 (audit item: expired-token coverage)."""
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from jose import jwt

from app.config import settings
from app.core.security import decode_access_token


def _mint(subject: str, lifetime: timedelta) -> str:
    moment = datetime.now(timezone.utc) + lifetime
    payload = {"sub": subject, "role": "student", "exp": moment}
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def _fresh_subject(client) -> str:
    unique = uuid.uuid4().hex[:10]
    created = client.post("/api/auth/register", json={
        "email": f"expired-token-{unique}@example.com", "password": "expired-token-pw",
        "full_name": "Expiry Tester",
    })
    assert created.status_code == 201, created.text
    claims = jwt.decode(created.json()["access_token"], settings.jwt_secret,
                        algorithms=[settings.jwt_algorithm])
    return str(claims["sub"])


def test_decode_rejects_past_exp():
    assert decode_access_token(_mint("1", timedelta(minutes=-5))) is None


def test_decode_accepts_future_exp():
    assert decode_access_token(_mint("1", timedelta(minutes=5))) == "1"


@pytest.mark.parametrize("path", ["/api/auth/me", "/api/careers"])
def test_expired_token_gets_401_on_protected_routes(client, path):
    subject = _fresh_subject(client)
    expired = _mint(subject, timedelta(minutes=-5))
    response = client.get(path, headers={"Authorization": f"Bearer {expired}"})
    assert response.status_code == 401
    body = response.json()
    assert body["error_code"] == "INVALID_TOKEN"


def test_fresh_token_still_works_as_control(client):
    subject = _fresh_subject(client)
    fresh = _mint(subject, timedelta(minutes=5))
    response = client.get("/api/auth/me", headers={"Authorization": f"Bearer {fresh}"})
    assert response.status_code == 200
    assert str(response.json()["id"]) == subject
