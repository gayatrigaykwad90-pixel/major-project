from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app


def test_register_login_and_protected_route() -> None:
    email = f"auth-{uuid4().hex}@example.com"
    with TestClient(app) as client:
        unauthenticated = client.get("/api/profile/ping")
        assert unauthenticated.status_code == 401
        assert unauthenticated.json()["error_code"] == "INVALID_TOKEN"

        registration = client.post("/api/auth/register", json={
            "email": email, "password": "secure-password", "full_name": "Test Student",
        })
        assert registration.status_code == 201
        access_token = registration.json()["access_token"]

        login = client.post("/api/auth/login", json={"email": email, "password": "secure-password"})
        assert login.status_code == 200
        assert login.json()["token_type"] == "bearer"

        protected = client.get("/api/profile/ping", headers={"Authorization": f"Bearer {access_token}"})
        assert protected.status_code == 200
        assert protected.json()["status"] == "ok"

        profile = client.get("/api/profile", headers={"Authorization": f"Bearer {access_token}"})
        assert profile.status_code == 200
        assert profile.json()["user_id"] == protected.json()["user_id"]

        rejected = client.get("/api/profile/ping", headers={"Authorization": "Bearer not-a-jwt"})
        assert rejected.status_code == 401
        assert rejected.json() == {
            "detail": "Invalid authentication credentials",
            "error_code": "INVALID_TOKEN",
        }


def test_duplicate_registration_uses_error_envelope() -> None:
    email = f"duplicate-{uuid4().hex}@example.com"
    with TestClient(app) as client:
        payload = {"email": email, "password": "secure-password", "full_name": "Test Student"}
        assert client.post("/api/auth/register", json=payload).status_code == 201
        duplicate = client.post("/api/auth/register", json=payload)
        assert duplicate.status_code == 409
        assert duplicate.json()["error_code"] == "EMAIL_EXISTS"
