"""Migration 0008 integration tests against a dedicated PostgreSQL CI service.

The tests only run when the CI-specific target variables are supplied. They
refuse every database except the named disposable CI database and put each
test's objects in a fresh schema that is dropped during fixture teardown.
"""

import importlib.util
import os
import re
from pathlib import Path
from uuid import uuid4

import pytest
import sqlalchemy as sa
from alembic.config import Config
from sqlalchemy import URL, inspect, text
from sqlalchemy.exc import IntegrityError

import app.models  # noqa: F401 -- register current metadata for revision 0001
from alembic import command
from app.config import settings

BACKEND_ROOT = Path(__file__).resolve().parents[2]
MIGRATION_PATH = BACKEND_ROOT / "alembic/versions/0008_email_delivery_infrastructure.py"
_MIGRATION_SPEC = importlib.util.spec_from_file_location("migration_0008", MIGRATION_PATH)
assert _MIGRATION_SPEC is not None and _MIGRATION_SPEC.loader is not None
migration_0008 = importlib.util.module_from_spec(_MIGRATION_SPEC)
_MIGRATION_SPEC.loader.exec_module(migration_0008)

TEST_DATABASE = "edugraph_migration_test"
TEST_USER = "edugraph_migration_test"


def _test_database_url() -> URL:
    if (
        os.getenv("GITHUB_ACTIONS") != "true"
        or os.getenv("GITHUB_JOB") != "email-migration-postgresql"
    ):
        pytest.skip("PostgreSQL migration tests run only in their disposable GitHub Actions job")
    values = {
        "host": os.getenv("PG_TEST_HOST"),
        "user": os.getenv("PG_TEST_USER"),
        "password": os.getenv("PG_TEST_PASSWORD"),
        "database": os.getenv("PG_TEST_DATABASE"),
    }
    if not all(values.values()):
        raise RuntimeError("PostgreSQL migration test target is incompletely configured")
    if (
        values["host"] not in {"postgres", "127.0.0.1"}
        or values["user"] != TEST_USER
        or values["database"] != TEST_DATABASE
    ):
        raise RuntimeError("Refusing a PostgreSQL target outside the dedicated migration-test service")
    return URL.create(
        "postgresql+psycopg",
        username=values["user"],
        password=values["password"],
        host=values["host"],
        port=5432,
        database=values["database"],
    )


def test_dedicated_postgresql_job_fails_when_database_configuration_is_missing(monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("GITHUB_JOB", "email-migration-postgresql")
    for name in ("PG_TEST_HOST", "PG_TEST_USER", "PG_TEST_PASSWORD", "PG_TEST_DATABASE"):
        monkeypatch.delenv(name, raising=False)

    with pytest.raises(RuntimeError, match="incompletely configured"):
        _test_database_url()


@pytest.fixture
def pg_migration_target(monkeypatch):
    base_url = _test_database_url()
    schema = f"email_migration_test_{uuid4().hex}"
    if not re.fullmatch(r"email_migration_test_[0-9a-f]{32}", schema):
        raise RuntimeError("Generated PostgreSQL test schema name failed its safety check")

    admin_engine = sa.create_engine(base_url)
    schema_created = False
    isolated_engine = None
    try:
        with admin_engine.begin() as connection:
            current_database = connection.scalar(text("SELECT current_database()"))
            if current_database != TEST_DATABASE:
                raise RuntimeError("Refusing PostgreSQL migration tests outside the disposable database")
            connection.exec_driver_sql(f'CREATE SCHEMA "{schema}"')
            schema_created = True

        isolated_url = base_url.update_query_dict({"options": f"-csearch_path={schema}"})
        isolated_engine = sa.create_engine(isolated_url)
        with isolated_engine.connect() as connection:
            if connection.scalar(text("SELECT current_database()")) != TEST_DATABASE:
                raise RuntimeError("PostgreSQL test connection escaped its disposable database")
            if connection.scalar(text("SELECT current_schema()")) != schema:
                raise RuntimeError("PostgreSQL test connection escaped its isolated schema")

        monkeypatch.setattr(settings, "database_url", isolated_url.render_as_string(hide_password=False))
        yield isolated_url.render_as_string(hide_password=False)
    finally:
        if isolated_engine is not None:
            isolated_engine.dispose()
        if schema_created:
            with admin_engine.begin() as connection:
                if connection.scalar(text("SELECT current_database()")) != TEST_DATABASE:
                    raise RuntimeError("Refusing PostgreSQL test schema cleanup outside test database")
                connection.exec_driver_sql(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')
        admin_engine.dispose()


def _alembic_config() -> Config:
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    # env.py reads the patched Settings value; avoid putting a password-bearing
    # URL into ConfigParser or pytest output.
    return config


def _upgrade_to_0007_and_remove_0008_objects(database_url: str) -> None:
    """Simulate a real 0007 schema despite revision 0001's live metadata."""
    config = _alembic_config()
    command.upgrade(config, "0007_enrollment_requests")
    engine = sa.create_engine(database_url)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("DROP TABLE email_notification_outbox")
            connection.exec_driver_sql("DROP TABLE email_verification_tokens")
            connection.exec_driver_sql("ALTER TABLE users DROP COLUMN email_verified_at")
            version = connection.scalar(text("SELECT version_num FROM alembic_version"))
            assert version == "0007_enrollment_requests"
    finally:
        engine.dispose()


def _insert_user(connection, email: str) -> int:
    return connection.execute(
        text(
            "INSERT INTO users (email, password_hash, full_name, is_active, role) "
            "VALUES (:email, 'test-hash', 'Migration Test', TRUE, 'student') RETURNING id"
        ),
        {"email": email},
    ).scalar_one()


def test_postgresql_upgrade_schema_and_partial_unique_token_index(pg_migration_target):
    _upgrade_to_0007_and_remove_0008_objects(pg_migration_target)
    command.upgrade(_alembic_config(), "head")

    engine = sa.create_engine(pg_migration_target)
    try:
        inspector = inspect(engine)
        assert inspector.has_table("email_verification_tokens")
        assert inspector.has_table("email_notification_outbox")
        user_columns = {column["name"]: column for column in inspector.get_columns("users")}
        assert user_columns["email_verified_at"]["type"].timezone is True
        token_columns = {column["name"] for column in inspector.get_columns("email_verification_tokens")}
        assert token_columns == {
            "id", "user_id", "token_hash", "expires_at", "consumed_at", "created_at",
        }
        outbox_columns = {column["name"] for column in inspector.get_columns("email_notification_outbox")}
        assert outbox_columns == {
            "id", "event_key", "notification_type", "recipient_user_id", "recipient_email",
            "subject", "text_body", "html_body", "state", "attempt_count", "next_attempt_at",
            "lease_expires_at", "lease_token", "last_error", "created_at", "updated_at", "sent_at",
        }
        assert inspector.get_pk_constraint("email_verification_tokens")["constrained_columns"] == ["id"]
        assert inspector.get_pk_constraint("email_notification_outbox")["constrained_columns"] == ["id"]
        token_fks = inspector.get_foreign_keys("email_verification_tokens")
        assert any(
            fk["referred_table"] == "users"
            and (fk.get("options") or {}).get("ondelete", "").upper() == "CASCADE"
            for fk in token_fks
        )
        outbox_fks = inspector.get_foreign_keys("email_notification_outbox")
        assert any(
            fk["referred_table"] == "users"
            and (fk.get("options") or {}).get("ondelete", "").upper() == "SET NULL"
            for fk in outbox_fks
        )
        outbox_checks = {
            check["name"]: check["sqltext"]
            for check in inspector.get_check_constraints("email_notification_outbox")
        }
        assert "cancelled" in outbox_checks["ck_email_notification_outbox_state"]
        assert "ck_email_notification_outbox_attempt_count" in outbox_checks
        token_checks = {
            check["name"] for check in inspector.get_check_constraints("email_verification_tokens")
        }
        assert "ck_email_verification_tokens_hash_length" in token_checks
        assert "uq_email_verification_tokens_hash" in {
            item["name"] for item in inspector.get_unique_constraints("email_verification_tokens")
        }
        assert "uq_email_notification_outbox_event_key" in {
            item["name"] for item in inspector.get_unique_constraints("email_notification_outbox")
        }

        indexes = {item["name"]: item for item in inspector.get_indexes("email_verification_tokens")}
        partial = indexes["uq_email_verification_tokens_one_unconsumed_per_user"]
        assert partial["unique"] is True
        assert partial["column_names"] == ["user_id"]
        assert "consumed_at IS NULL" in str(partial["dialect_options"]["postgresql_where"])
        outbox_indexes = {
            item["name"] for item in inspector.get_indexes("email_notification_outbox")
        }
        assert {
            "ix_email_notification_outbox_recipient_user_id",
            "ix_email_notification_outbox_ready",
            "ix_email_notification_outbox_lease",
        } <= outbox_indexes

        with engine.begin() as connection:
            user_id = _insert_user(connection, "partial-index@example.test")
            connection.execute(
                text(
                    "INSERT INTO email_verification_tokens (user_id, token_hash, expires_at) "
                    "VALUES (:user_id, :token_hash, TIMESTAMPTZ '2030-01-01 00:00:00+00')"
                ),
                {"user_id": user_id, "token_hash": "a" * 64},
            )
            connection.execute(
                text(
                    "INSERT INTO email_verification_tokens "
                    "(user_id, token_hash, expires_at, consumed_at) "
                    "VALUES (:user_id, :token_hash, TIMESTAMPTZ '2030-01-01 00:00:00+00', "
                    "TIMESTAMPTZ '2029-01-01 00:00:00+00')"
                ),
                {"user_id": user_id, "token_hash": "b" * 64},
            )
        with pytest.raises(IntegrityError):
            with engine.begin() as connection:
                connection.execute(
                    text(
                        "INSERT INTO email_verification_tokens (user_id, token_hash, expires_at) "
                        "VALUES (:user_id, :token_hash, TIMESTAMPTZ '2030-01-01 00:00:00+00')"
                    ),
                    {"user_id": user_id, "token_hash": "c" * 64},
                )
    finally:
        engine.dispose()


def test_postgresql_upgrade_rejects_incomplete_existing_table(pg_migration_target):
    _upgrade_to_0007_and_remove_0008_objects(pg_migration_target)
    engine = sa.create_engine(pg_migration_target)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "CREATE TABLE email_verification_tokens (id INTEGER PRIMARY KEY)"
            )
    finally:
        engine.dispose()

    with pytest.raises(RuntimeError, match="missing required columns"):
        command.upgrade(_alembic_config(), "head")

    engine = sa.create_engine(pg_migration_target)
    try:
        inspector = inspect(engine)
        assert "email_verified_at" not in {
            column["name"] for column in inspector.get_columns("users")
        }
        with engine.connect() as connection:
            assert connection.scalar(text("SELECT version_num FROM alembic_version")) == (
                "0007_enrollment_requests"
            )
    finally:
        engine.dispose()


def test_postgresql_upgrade_rejects_unowned_sequence_default(pg_migration_target):
    _upgrade_to_0007_and_remove_0008_objects(pg_migration_target)
    engine = sa.create_engine(pg_migration_target)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("CREATE SEQUENCE unrelated_email_token_id_seq")
            connection.exec_driver_sql(
                """
                CREATE TABLE email_verification_tokens (
                    id INTEGER PRIMARY KEY
                        DEFAULT nextval('unrelated_email_token_id_seq'::regclass),
                    user_id INTEGER NOT NULL
                        REFERENCES users(id) ON DELETE CASCADE,
                    token_hash VARCHAR(64) NOT NULL UNIQUE,
                    expires_at TIMESTAMP WITH TIME ZONE NOT NULL,
                    consumed_at TIMESTAMP WITH TIME ZONE,
                    created_at TIMESTAMP WITH TIME ZONE NOT NULL DEFAULT now(),
                    CONSTRAINT ck_email_verification_tokens_hash_length
                        CHECK (length(token_hash) = 64)
                )
                """
            )
    finally:
        engine.dispose()

    with pytest.raises(RuntimeError, match=r"email_verification_tokens\.id default"):
        command.upgrade(_alembic_config(), "head")


def test_postgresql_upgrade_rejects_same_name_hash_index(pg_migration_target):
    config = _alembic_config()
    command.upgrade(config, "0007_enrollment_requests")
    engine = sa.create_engine(pg_migration_target)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("DROP INDEX ix_email_verification_tokens_user_id")
            connection.exec_driver_sql(
                "CREATE INDEX ix_email_verification_tokens_user_id "
                "ON email_verification_tokens USING hash (user_id)"
            )
    finally:
        engine.dispose()

    with pytest.raises(RuntimeError, match="index .* does not match"):
        command.upgrade(config, "head")


def test_postgresql_downgrade_removes_email_schema_and_data(pg_migration_target):
    _upgrade_to_0007_and_remove_0008_objects(pg_migration_target)
    config = _alembic_config()
    command.upgrade(config, "head")
    engine = sa.create_engine(pg_migration_target)
    try:
        with engine.begin() as connection:
            user_id = _insert_user(connection, "downgrade@example.test")
            connection.execute(
                text(
                    "INSERT INTO email_notification_outbox "
                    "(event_key, notification_type, recipient_user_id, recipient_email, subject, text_body) "
                    "VALUES ('ci-downgrade-event', 'test', :user_id, 'downgrade@example.test', "
                    "'test subject', 'test body')"
                ),
                {"user_id": user_id},
            )
    finally:
        engine.dispose()

    command.downgrade(config, "0007_enrollment_requests")
    engine = sa.create_engine(pg_migration_target)
    try:
        inspector = inspect(engine)
        assert not inspector.has_table("email_notification_outbox")
        assert not inspector.has_table("email_verification_tokens")
        assert "email_verified_at" not in {
            column["name"] for column in inspector.get_columns("users")
        }
        with engine.connect() as connection:
            assert connection.scalar(
                text("SELECT count(*) FROM users WHERE email = 'downgrade@example.test'")
            ) == 1
    finally:
        engine.dispose()
