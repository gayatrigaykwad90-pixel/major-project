"""HTTP-level tests: login throttling and counter reset (audit item: rate limiting)."""
import uuid

from app.core.rate_limit import login_rate_limiter


def _new_account(client, suffix: str) -> dict:
    email = f"throttle-{suffix}-{uuid.uuid4().hex[:8]}@example.com"
    password = "throttle-password-1"
    created = client.post("/api/auth/register", json={
        "email": email, "password": password, "full_name": "Throttle Tester",
    })
    assert created.status_code == 201, created.text
    login_rate_limiter.clear()  # registration must never influence the budget
    return {"email": email, "password": password}


def _login(client, creds, password=None):
    return client.post("/api/auth/login", json={
        "email": creds["email"], "password": password or creds["password"],
    })


def test_sixth_failed_login_is_throttled(client):
    creds = _new_account(client, "sixth")
    for _ in range(5):
        assert _login(client, creds, password="wrong-password").status_code == 401
    throttled = _login(client, creds, password="wrong-password")
    assert throttled.status_code == 429
    assert "Retry-After" in throttled.headers
    body = throttled.json()
    assert body["error_code"] == "RATE_LIMITED"
    assert isinstance(body["detail"], str)


def test_throttle_wins_even_with_the_correct_password(client):
    creds = _new_account(client, "correct")
    for _ in range(5):
        assert _login(client, creds, password="wrong-password").status_code == 401
    assert _login(client, creds).status_code == 429


def test_successful_login_resets_the_budget(client):
    creds = _new_account(client, "reset")
    for _ in range(4):
        assert _login(client, creds, password="wrong-password").status_code == 401
    assert _login(client, creds).status_code == 200, "correct login still under limit"
    for _ in range(4):  # fresh budget after the success
        assert _login(client, creds, password="wrong-password").status_code == 401
