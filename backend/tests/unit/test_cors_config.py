"""CORS allowlist parsing/validation: deny-by-default, no wildcards, fail fast."""

import pytest
from pydantic import ValidationError

from app.config import Settings, parse_cors_origins


def test_default_is_deny_by_default() -> None:
    assert parse_cors_origins("") == []
    assert parse_cors_origins(None) == []  # type: ignore[arg-type]
    defaults = Settings()
    assert defaults.cors_allowed_origins == ""
    assert defaults.cors_allow_credentials is False
    assert defaults.security_hsts_enabled is False


def test_parses_multiple_origins_with_normalisation() -> None:
    parsed = parse_cors_origins("HTTPS://App.Example.COM, http://localhost:5173 ,")
    assert parsed == ["https://app.example.com", "http://localhost:5173"]


def test_default_ports_are_stripped_but_explicit_ports_kept() -> None:
    parsed = parse_cors_origins(
        "https://a.example:443,http://b.example:80,http://c.example:5173,https://d.example:8443"
    )
    assert parsed == [
        "https://a.example",
        "http://b.example",
        "http://c.example:5173",
        "https://d.example:8443",
    ]


@pytest.mark.parametrize(
    "value",
    [
        "*",  # wildcard must never be accepted
        "https://*.example.com",
        "app.example.com",  # missing scheme
        "https://app.example.com/",  # trailing slash
        "https://app.example.com/app",  # path
        "https://app.example.com?x=1",  # query
        "ftp://files.example.com",  # non-http scheme
        "null",  # sandboxed/file origins are never allowlisted
        "https://",
    ],
)
def test_invalid_origins_are_rejected(value: str) -> None:
    with pytest.raises((ValueError, ValidationError)):
        parse_cors_origins(value)
    with pytest.raises(ValidationError):
        Settings(cors_allowed_origins=value)


def test_settings_normalises_and_joins_valid_origins() -> None:
    configured = Settings(cors_allowed_origins="HTTPS://App.Example.COM,http://localhost:5173")
    assert configured.cors_allowed_origins == "https://app.example.com,http://localhost:5173"
