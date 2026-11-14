import logging
import re
from urllib.parse import urlsplit

from pydantic import Field, ValidationInfo, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

logger = logging.getLogger(__name__)

# Well-known placeholder values that must never sign real tokens.
INSECURE_JWT_SECRETS = frozenset({
    "change-me-in-production",
    "replace-with-a-long-random-secret",
    "change-me",
    "changeme",
    "secret",
})
MIN_JWT_SECRET_LENGTH = 32
_GENERATE_HINT = (
    'Generate one with: python -c "import secrets; print(secrets.token_urlsafe(48))" '
    "and set JWT_SECRET in the environment (see README)."
)

# scheme://host[:port] — no path, query, wildcard, or trailing slash, matching
# what browsers actually send in the Origin header.
_ORIGIN_PATTERN = re.compile(
    r"^(https?)://(\[[0-9a-fA-F:.]+\]|[A-Za-z0-9.\-]+)(?::(\d{1,5}))?$"
)


def parse_cors_origins(value: str) -> list[str]:
    """Parse and validate a comma-separated CORS origin allowlist.

    Cross-origin browser access is denied by default (empty list). Entries are
    normalised to lowercase and default ports are dropped so comparisons match
    the exact ``Origin`` browsers send. Wildcards (``*``), missing schemes,
    paths, and trailing slashes are rejected loudly — a silently ignored typo
    would deny legitimate frontends, and a silently honoured wildcard would
    defeat the point of the allowlist.
    """
    origins: list[str] = []
    for entry in (value or "").split(","):
        origin = entry.strip()
        if not origin:
            continue
        match = _ORIGIN_PATTERN.fullmatch(origin.lower())
        if match is None:
            raise ValueError(
                f"CORS origin {origin!r} is invalid; use scheme://host[:port] with "
                "no path, wildcard, or trailing slash (e.g. https://app.example.com)"
            )
        scheme, host, port = match.group(1), match.group(2), match.group(3)
        default_port = (scheme == "https" and port == "443") or (scheme == "http" and port == "80")
        if port and not default_port:
            origins.append(f"{scheme}://{host}:{port}")
        else:
            origins.append(f"{scheme}://{host}")
    return origins


class Settings(BaseSettings):
    app_name: str = "EduGraph API"
    api_prefix: str = "/api"
    app_env: str = "development"
    allow_demo_accounts: bool = False
    demo_seed_password: str | None = None
    database_url: str = "sqlite:///./edugraph.db"
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60
    # Email delivery stays disabled until an operator selects a registered
    # provider adapter. No provider credentials are stored in source.
    email_provider: str = "unconfigured"
    # Brevo transactional email provider configuration (only required when
    # EMAIL_PROVIDER=brevo). Kept server-side only; never leaked to frontend.
    brevo_api_key: str | None = None
    brevo_sender_email: str | None = None
    brevo_sender_name: str = "EduGraph"
    email_timeout_seconds: float = Field(default=10.0, gt=0)
    email_worker_batch_size: int = Field(default=25, ge=1)
    email_worker_lease_seconds: int = Field(default=120, ge=1)
    email_max_attempts: int = Field(default=5, ge=1)
    email_retry_base_seconds: int = Field(default=30, ge=1)
    email_retry_max_seconds: int = Field(default=3600, ge=1)
    email_verification_base_url: str = "http://localhost:5173"
    email_verification_token_minutes: int = Field(default=1440, ge=1)
    # When "true", the notification worker runs continuously (long-lived
    # process) instead of delivering one batch and exiting. Intended for
    # container deployments where the worker is its own service.
    email_worker_continuous: str = "false"
    # When False (external demonstration), student registration and login proceed
    # without requiring email verification. The email verification implementation
    # (services, routes, models, schemas, tables) is fully preserved and can be
    # re-enabled by setting this to True. Default True so production is never
    # accidentally weakened.
    email_verification_required_for_student_login: bool = True
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "change-me"
    neo4j_scripts_dir: str = "../neo4j"
    upload_dir: str = "./uploads"
    max_upload_bytes: int = 10 * 1024 * 1024
    # Login throttling (per client IP, failed attempts only).
    login_rate_limit_attempts: int = 5
    login_rate_limit_window_seconds: int = 900
    # Upload abuse protection (per authenticated student).
    max_storage_bytes_per_owner: int = 100 * 1024 * 1024
    upload_rate_limit_attempts: int = 20
    upload_rate_limit_window_seconds: int = 60
    email_verification_rate_limit_attempts: int = Field(default=3, ge=1)
    email_verification_rate_limit_window_seconds: int = Field(default=3600, ge=1)
    # Cross-origin access: comma-separated exact origins
    # (e.g. "https://app.example.com,https://admin.example.com"). Empty — the
    # default — denies every cross-origin browser request; the shipped
    # same-origin setups (Vite proxy in dev, nginx /api proxy in production)
    # never need a value. Wildcards are rejected. CORS is browser metadata,
    # not authentication: every request is still authorized server-side.
    cors_allowed_origins: str = ""
    # Bearer tokens travel in headers, not cookies, so credentialed CORS is
    # off unless an operator deliberately fronts the API with cookie-based flows.
    cors_allow_credentials: bool = False
    # HSTS belongs at the TLS-terminating proxy (Caddy). Enable only when this
    # API itself terminates HTTPS, so plain-HTTP dev servers never emit it.
    security_hsts_enabled: bool = False
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_database_url(cls, v: str) -> str:
        if isinstance(v, str):
            v_stripped = v.strip()
            if v_stripped.startswith("postgres://"):
                return "postgresql+psycopg://" + v_stripped[len("postgres://"):]
            if v_stripped.startswith("postgresql://"):
                return "postgresql+psycopg://" + v_stripped[len("postgresql://"):]
        return v

    @field_validator("cors_allowed_origins")
    @classmethod
    def validate_cors_allowed_origins(cls, v: str) -> str:
        # Fail fast at startup on operator typos instead of silently denying
        # (or, worse, silently allowing) cross-origin access at runtime.
        return ",".join(parse_cors_origins(v))

    @field_validator("email_provider")
    @classmethod
    def normalize_email_provider(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in {"unconfigured", "fake", "brevo"}:
            raise ValueError(
                "EMAIL_PROVIDER must be one of: unconfigured, fake, brevo"
            )
        return normalized

    @model_validator(mode="after")
    def validate_email_delivery_settings(self):
        if self.app_env.strip().lower() == "production" and self.email_provider == "fake":
            raise ValueError("EMAIL_PROVIDER=fake is only allowed outside production")
        if self.email_timeout_seconds >= self.email_worker_lease_seconds:
            raise ValueError("EMAIL_TIMEOUT_SECONDS must be shorter than EMAIL_WORKER_LEASE_SECONDS")
        return self

    @model_validator(mode="after")
    def validate_email_verification_required_in_production(self):
        if (
            self.app_env.strip().lower() == "production"
            and not self.email_verification_required_for_student_login
        ):
            raise ValueError(
                "EMAIL_VERIFICATION_REQUIRED_FOR_STUDENT_LOGIN must be True in production; "
                "email verification cannot be optionally disabled for production deployments"
            )
        return self

    @model_validator(mode="after")
    def validate_brevo_production_config(self):
        """Require Brevo credentials when the brevo provider is selected in production."""
        if self.app_env.strip().lower() == "production" and self.email_provider == "brevo":
            missing = []
            if not self.brevo_api_key:
                missing.append("BREVO_API_KEY")
            if not self.brevo_sender_email:
                missing.append("BREVO_SENDER_EMAIL")
            if missing:
                raise ValueError(
                    f"EMAIL_PROVIDER=brevo in production requires: {', '.join(missing)}"
                )
        return self

    @field_validator("email_verification_base_url")
    @classmethod
    def validate_email_verification_base_url(cls, value: str, info: ValidationInfo) -> str:
        parsed = urlsplit(value)
        try:
            port = parsed.port
        except ValueError as exc:
            raise ValueError("EMAIL_VERIFICATION_BASE_URL contains an invalid port") from exc
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or (port is not None and not 1 <= port <= 65535)
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
            or parsed.username
            or parsed.password
        ):
            raise ValueError("EMAIL_VERIFICATION_BASE_URL must be an origin URL without credentials, path, query, or fragment")
        if str(info.data.get("app_env", "development")).strip().lower() == "production" and parsed.scheme != "https":
            raise ValueError("EMAIL_VERIFICATION_BASE_URL must use HTTPS in production")
        return f"{parsed.scheme}://{parsed.netloc}"


settings = Settings()


def jwt_secret_problem(secret: str) -> str | None:
    """Return why ``secret`` is unusable for signing, or ``None`` when it is safe."""
    value = secret.strip()
    if not value:
        return "JWT_SECRET is empty"
    if value.lower() in INSECURE_JWT_SECRETS:
        return "JWT_SECRET is a well-known placeholder value"
    if len(value) < MIN_JWT_SECRET_LENGTH:
        return f"JWT_SECRET is shorter than {MIN_JWT_SECRET_LENGTH} characters"
    return None


_warned_insecure_secret = False


def validate_jwt_secret() -> None:
    """Fail closed in production; warn once elsewhere so development keeps working."""
    global _warned_insecure_secret
    problem = jwt_secret_problem(settings.jwt_secret)
    if problem is None:
        return
    if settings.app_env.strip().lower() == "production":
        raise RuntimeError(f"Refusing to start: {problem}. {_GENERATE_HINT}")
    if not _warned_insecure_secret:
        _warned_insecure_secret = True
        logger.warning("INSECURE JWT SECRET (development/test only): %s. %s", problem, _GENERATE_HINT)
