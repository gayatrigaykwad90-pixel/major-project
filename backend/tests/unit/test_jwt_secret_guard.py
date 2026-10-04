"""Startup guard: development tolerates a placeholder JWT secret, production must not."""
import pytest

from app.config import (
    INSECURE_JWT_SECRETS,
    MIN_JWT_SECRET_LENGTH,
    jwt_secret_problem,
    settings,
    validate_jwt_secret,
)


def test_placeholder_secrets_are_rejected() -> None:
    for secret in INSECURE_JWT_SECRETS:
        assert jwt_secret_problem(secret) is not None


def test_empty_and_short_secrets_are_rejected() -> None:
    assert jwt_secret_problem("") is not None
    assert jwt_secret_problem("   ") is not None
    assert jwt_secret_problem("x" * (MIN_JWT_SECRET_LENGTH - 1)) is not None


def test_strong_secret_is_accepted() -> None:
    assert jwt_secret_problem("y" * MIN_JWT_SECRET_LENGTH) is None
    assert jwt_secret_problem("-".join(["abcd"] * 12)) is None


def test_production_refuses_default_secret(monkeypatch) -> None:
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "jwt_secret", "change-me-in-production")
    with pytest.raises(RuntimeError, match="Refusing to start"):
        validate_jwt_secret()


def test_development_warns_but_starts_with_default_secret(monkeypatch) -> None:
    monkeypatch.setattr(settings, "app_env", "development")
    monkeypatch.setattr(settings, "jwt_secret", "change-me-in-production")
    validate_jwt_secret()  # must not raise outside production


def test_production_starts_with_strong_secret(monkeypatch) -> None:
    monkeypatch.setattr(settings, "app_env", "production")
    monkeypatch.setattr(settings, "jwt_secret", "s" * 64)
    validate_jwt_secret()  # must not raise