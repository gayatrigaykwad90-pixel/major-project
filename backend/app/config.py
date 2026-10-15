import logging

from pydantic import field_validator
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


class Settings(BaseSettings):
    app_name: str = "EduGraph API"
    api_prefix: str = "/api"
    app_env: str = "development"
    allow_demo_accounts: bool = False
    database_url: str = "sqlite:///./edugraph.db"
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 60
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
