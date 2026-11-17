"""Offline guards for database configuration wiring (no real DB connection).

These tests lock the invariants required before pointing EduGraph at a managed
PostgreSQL target (e.g. Neon): the app, Alembic, and both Compose modes must
resolve one URL source, credentials stay in untracked files, and the psycopg
driver is present. They read source/config files only and never open a socket.
"""
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_settings_bind_env_file_relative_to_working_directory() -> None:
    """Host-run resolves ``.env`` from CWD, i.e. ``backend/.env`` in dev."""
    from app.config import Settings

    assert Settings.model_config.get("env_file") == ".env"


def test_database_url_defaults_to_sqlite_fallback() -> None:
    """Without DATABASE_URL the app falls back to SQLite — never silently so.

    Documents why host-run mode MUST carry the real DATABASE_URL in
    ``backend/.env``: an empty value falls back to ``sqlite:///./edugraph.db``.
    """
    from app.config import Settings

    default = Settings(_env_file=None).database_url
    assert default.startswith("sqlite:///"), default


def test_neon_url_normalizes_to_psycopg3_driver() -> None:
    """Neon URLs from dashboard may use postgresql:// or postgres://; both normalize to psycopg3."""
    from app.config import Settings

    s1 = Settings(_env_file=None, database_url="postgresql://user:pass@ep-demo.example/neondb?sslmode=require")
    assert s1.database_url == "postgresql+psycopg://user:pass@ep-demo.example/neondb?sslmode=require"

    s2 = Settings(_env_file=None, database_url="postgres://user:pass@ep-demo.example/neondb?sslmode=require")
    assert s2.database_url == "postgresql+psycopg://user:pass@ep-demo.example/neondb?sslmode=require"

    s3 = Settings(_env_file=None, database_url="postgresql+psycopg://user:pass@ep-demo.example/neondb?sslmode=require")
    assert s3.database_url == "postgresql+psycopg://user:pass@ep-demo.example/neondb?sslmode=require"
    assert "sslmode=require" in s3.database_url


def test_database_engine_configures_pool_pre_ping() -> None:
    """Database engine enables pool_pre_ping for remote Neon PostgreSQL connections."""
    source = _read(BACKEND_DIR / "app" / "database.py")
    assert "pool_pre_ping" in source


def test_alembic_takes_url_from_app_settings() -> None:
    """Alembic's effective URL must be sourced from the same settings object."""
    source = _read(BACKEND_DIR / "alembic" / "env.py")
    assert "from app.config import settings" in source
    assert 'config.set_main_option("sqlalchemy.url", settings.database_url.replace("%", "%%"))' in source


def test_dev_compose_backend_reads_root_env_without_hardcoded_url() -> None:
    """Dev Compose injects the root ``.env``; no credential/URL is embedded."""
    compose = _read(REPO_ROOT / "docker-compose.yml")
    assert "env_file: .env" in compose
    assert "postgresql://" not in compose
    assert "postgres://" not in compose


def test_production_compose_requires_explicit_database_url() -> None:
    """Prod Compose fails fast instead of defaulting to a local database."""
    compose = _read(REPO_ROOT / "docker-compose.production.yml")
    assert "${DATABASE_URL:?" in compose


def test_env_templates_contain_no_real_host_credentials() -> None:
    """Tracked templates may document shape only — never a live database host."""
    forbidden = ("neon.tech", "supabase.co", "amazonaws.com", "rds.amazonaws")
    for name in (".env.example", "production.env.example"):
        content = _read(REPO_ROOT / name).lower()
        for marker in forbidden:
            assert marker not in content, f"{name} must not reference {marker}"


def test_env_files_are_gitignored_with_example_exception() -> None:
    """Credentials live only in ignored files; templates stay tracked."""
    gitignore = _read(REPO_ROOT / ".gitignore")
    assert "\n.env\n" in gitignore or gitignore.startswith(".env\n")
    assert ".env.*" in gitignore
    assert "!.env.example" in gitignore


def test_psycopg_driver_is_installed() -> None:
    """Neon PostgreSQL connections use ``postgresql+psycopg://`` — driver must exist."""
    import psycopg

    assert psycopg.__version__.split(".", 1)[0] == "3"
