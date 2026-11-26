"""Migration 0008 tests use only fresh, disposable SQLite databases."""

import importlib.util
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.config import Config
from sqlalchemy import inspect

import app.models  # noqa: F401 -- register current metadata for revision 0001
from alembic import command
from app.config import settings
from app.models.email_delivery import EmailNotificationOutbox, EmailVerificationToken

BACKEND_ROOT = Path(__file__).resolve().parents[2]
MIGRATION_PATH = BACKEND_ROOT / "alembic/versions/0008_email_delivery_infrastructure.py"
_MIGRATION_SPEC = importlib.util.spec_from_file_location("migration_0008", MIGRATION_PATH)
assert _MIGRATION_SPEC is not None and _MIGRATION_SPEC.loader is not None
migration_0008 = importlib.util.module_from_spec(_MIGRATION_SPEC)
_MIGRATION_SPEC.loader.exec_module(migration_0008)


def test_normalize_sql_removes_postgresql_length_type_casts():
    assert migration_0008._normalize_sql("token_hash::varchar(64)") == "token_hash"


def _alembic_config(database_url: str, monkeypatch) -> Config:
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    monkeypatch.setattr(settings, "database_url", database_url)
    return config


def _sqlite_url(path: Path) -> str:
    return f"sqlite:///{path}"


def test_postgresql_index_validation_accepts_expected_btree_definition():
    reflected = {
        "column_names": ["user_id"],
        "unique": True,
        "dialect_options": {
            "postgresql_where": "consumed_at IS NULL",
            "postgresql_include": [],
        },
    }
    assert migration_0008._index_matches(
        reflected,
        columns=("user_id",),
        unique=True,
        predicate="consumed_at IS NULL",
        dialect="postgresql",
    )


@pytest.mark.parametrize(
    "incompatible",
    [
        {"dialect_options": {"postgresql_using": "hash"}},
        {"dialect_options": {"postgresql_ops": {"user_id": "text_pattern_ops"}}},
        {"dialect_options": {"postgresql_include": ["created_at"]}},
        {"dialect_options": {"postgresql_with": {"fillfactor": "70"}}},
        {"dialect_options": {"postgresql_nulls_not_distinct": True}},
        {"dialect_options": {"postgresql_invalid": True}},
        {"column_sorting": {"user_id": ("desc",)}},
        {"expressions": ["lower(user_id)"]},
    ],
)
def test_postgresql_index_validation_rejects_nonstandard_definitions(incompatible):
    reflected = {
        "column_names": ["user_id"],
        "unique": True,
        "dialect_options": {"postgresql_where": "consumed_at IS NULL"},
        **incompatible,
    }
    assert not migration_0008._index_matches(
        reflected,
        columns=("user_id",),
        unique=True,
        predicate="consumed_at IS NULL",
        dialect="postgresql",
    )


def _downgrade_email_schema_to_0007(engine):
    with engine.begin() as connection:
        connection.exec_driver_sql("DROP TABLE email_notification_outbox")
        connection.exec_driver_sql("DROP TABLE email_verification_tokens")
        connection.exec_driver_sql("ALTER TABLE users DROP COLUMN email_verified_at")


def _assert_model_table_parity(connection, model):
    inspector = inspect(connection)
    actual_columns = {
        column["name"]: column for column in inspector.get_columns(model.__tablename__)
    }
    assert set(actual_columns) == set(model.__table__.columns.keys())
    actual_indexes = {index["name"]: index for index in inspector.get_indexes(model.__tablename__)}
    for expected in model.__table__.indexes:
        actual = actual_indexes[expected.name]
        assert tuple(actual["column_names"]) == tuple(column.name for column in expected.columns)
        assert bool(actual["unique"]) == bool(expected.unique)
        if expected.name == "uq_email_verification_tokens_one_unconsumed_per_user":
            where = actual["dialect_options"]["sqlite_where"]
            assert "consumed_at IS NULL" in str(where)


def test_clean_database_upgrades_through_complete_migration_chain(tmp_path, monkeypatch):
    url = _sqlite_url(tmp_path / "clean-chain.sqlite")
    config = _alembic_config(url, monkeypatch)
    command.upgrade(config, "head")

    engine = sa.create_engine(url)
    try:
        inspector = inspect(engine)
        assert inspector.has_table("email_verification_tokens")
        assert inspector.has_table("email_notification_outbox")
        assert "email_verified_at" in {column["name"] for column in inspector.get_columns("users")}
        with engine.connect() as connection:
            _assert_model_table_parity(connection, EmailVerificationToken)
            _assert_model_table_parity(connection, EmailNotificationOutbox)
    finally:
        engine.dispose()


def test_database_at_0007_gets_email_schema(tmp_path, monkeypatch):
    url = _sqlite_url(tmp_path / "from-0007.sqlite")
    config = _alembic_config(url, monkeypatch)
    command.upgrade(config, "head")
    engine = sa.create_engine(url)
    try:
        _downgrade_email_schema_to_0007(engine)
    finally:
        engine.dispose()
    command.stamp(config, "0007_enrollment_requests")
    command.upgrade(config, "head")
    engine = sa.create_engine(url)
    try:
        inspector = inspect(engine)
        assert inspector.has_table("email_verification_tokens")
        assert inspector.has_table("email_notification_outbox")
        assert "email_verified_at" in {column["name"] for column in inspector.get_columns("users")}
    finally:
        engine.dispose()


def test_partially_precreated_email_objects_are_completed(tmp_path, monkeypatch):
    url = _sqlite_url(tmp_path / "partial-email-schema.sqlite")
    config = _alembic_config(url, monkeypatch)
    command.upgrade(config, "head")
    engine = sa.create_engine(url)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql("DROP TABLE email_notification_outbox")
            connection.exec_driver_sql("DROP INDEX ix_email_verification_tokens_user_expiry")
    finally:
        engine.dispose()
    command.stamp(config, "0007_enrollment_requests")
    command.upgrade(config, "head")
    engine = sa.create_engine(url)
    try:
        inspector = inspect(engine)
        assert inspector.has_table("email_notification_outbox")
        indexes = {index["name"] for index in inspector.get_indexes("email_verification_tokens")}
        assert "ix_email_verification_tokens_user_expiry" in indexes
    finally:
        engine.dispose()


def test_incomplete_preexisting_table_fails_with_schema_diagnostic(tmp_path, monkeypatch):
    url = _sqlite_url(tmp_path / "incompatible-partial.sqlite")
    config = _alembic_config(url, monkeypatch)
    engine = sa.create_engine(url)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "CREATE TABLE users (id INTEGER PRIMARY KEY, email_verified_at DATETIME NULL)"
            )
            connection.exec_driver_sql(
                "CREATE TABLE email_verification_tokens (id INTEGER PRIMARY KEY)"
            )
    finally:
        engine.dispose()
    command.stamp(config, "0007_enrollment_requests")
    with pytest.raises(RuntimeError, match="missing required columns"):
        command.upgrade(config, "head")


def test_existing_index_with_incompatible_definition_fails_clearly(tmp_path, monkeypatch):
    url = _sqlite_url(tmp_path / "incompatible-index.sqlite")
    config = _alembic_config(url, monkeypatch)
    command.upgrade(config, "head")
    engine = sa.create_engine(url)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "DROP INDEX uq_email_verification_tokens_one_unconsumed_per_user"
            )
            connection.exec_driver_sql(
                "CREATE UNIQUE INDEX uq_email_verification_tokens_one_unconsumed_per_user "
                "ON email_verification_tokens (token_hash) WHERE consumed_at IS NULL"
            )
    finally:
        engine.dispose()
    command.stamp(config, "0007_enrollment_requests")
    with pytest.raises(RuntimeError, match="index .* does not match"):
        command.upgrade(config, "head")


def test_partial_unique_index_refuses_duplicate_unconsumed_tokens(tmp_path, monkeypatch):
    url = _sqlite_url(tmp_path / "duplicate-live-tokens.sqlite")
    config = _alembic_config(url, monkeypatch)
    command.upgrade(config, "head")
    engine = sa.create_engine(url)
    try:
        with engine.begin() as connection:
            connection.exec_driver_sql(
                "DROP INDEX uq_email_verification_tokens_one_unconsumed_per_user"
            )
            user_id = connection.execute(
                sa.text(
                    "INSERT INTO users (email, password_hash, full_name, is_active, role) "
                    "VALUES ('duplicate@example.test', 'unused', 'Duplicate', 1, 'student') RETURNING id"
                )
            ).scalar_one()
            connection.execute(
                sa.text(
                    "INSERT INTO email_verification_tokens (user_id, token_hash, expires_at) "
                    "VALUES (:user_id, :first_hash, '2026-12-01'), (:user_id, :second_hash, '2026-12-01')"
                ),
                {
                    "user_id": user_id,
                    "first_hash": "a" * 64,
                    "second_hash": "b" * 64,
                },
            )
    finally:
        engine.dispose()
    command.stamp(config, "0007_enrollment_requests")
    with pytest.raises(RuntimeError, match="multiple unconsumed tokens"):
        command.upgrade(config, "head")


def test_downgrade_removes_email_schema_and_its_data(tmp_path, monkeypatch):
    url = _sqlite_url(tmp_path / "downgrade.sqlite")
    config = _alembic_config(url, monkeypatch)
    command.upgrade(config, "head")
    engine = sa.create_engine(url)
    try:
        with engine.begin() as connection:
            user_id = connection.execute(
                sa.text(
                    "INSERT INTO users (email, password_hash, full_name, is_active, role) "
                    "VALUES ('migration@example.test', 'unused', 'Migration', 1, 'student') RETURNING id"
                )
            ).scalar_one()
            connection.execute(
                sa.text(
                    "INSERT INTO email_notification_outbox "
                    "(event_key, notification_type, recipient_user_id, recipient_email, subject, text_body) "
                    "VALUES ('audit-event', 'email_verification', :user_id, 'migration@example.test', 'Verify', 'body')"
                ),
                {"user_id": user_id},
            )
    finally:
        engine.dispose()

    command.downgrade(config, "0007_enrollment_requests")
    engine = sa.create_engine(url)
    try:
        inspector = inspect(engine)
        assert not inspector.has_table("email_notification_outbox")
        assert not inspector.has_table("email_verification_tokens")
        assert "email_verified_at" not in {
            column["name"] for column in inspector.get_columns("users")
        }
    finally:
        engine.dispose()


def test_existing_user_and_non_email_tables_survive_downgrade(tmp_path, monkeypatch):
    url = _sqlite_url(tmp_path / "downgrade-parity.sqlite")
    config = _alembic_config(url, monkeypatch)
    command.upgrade(config, "head")
    engine = sa.create_engine(url)
    try:
        with engine.begin() as connection:
            user_id = connection.execute(
                sa.text(
                    "INSERT INTO users (email, password_hash, full_name, is_active, role) "
                    "VALUES ('parity-keep@example.test', 'unused', 'Downgrade Parity', 1, 'student') "
                    "RETURNING id"
                )
            ).scalar_one()

            connection.execute(
                sa.text(
                    "INSERT INTO classrooms (name, teacher_user_id, created_at) "
                    "VALUES ('Parity Classroom', :user_id, '2026-01-01 00:00:00+00')"
                ).bindparams(user_id=user_id)
            )

            connection.execute(
                sa.text(
                    "INSERT INTO teacher_notes (teacher_id, student_id, note) "
                    "VALUES (:user_id, :user_id, 'Downgrade-parity note')"
                ).bindparams(user_id=user_id)
            )
    finally:
        engine.dispose()

    command.downgrade(config, "0007_enrollment_requests")
    engine = sa.create_engine(url)
    try:
        with engine.begin() as connection:
            remaining = connection.execute(
                sa.text("SELECT id, email, role FROM users WHERE id = :uid"),
                {"uid": user_id},
            ).fetchone()
            assert remaining is not None
            assert remaining[1] == "parity-keep@example.test"
            assert remaining[2] == "student"

            classroom = connection.execute(
                sa.text("SELECT id, name FROM classrooms WHERE teacher_user_id = :uid"),
                {"uid": user_id},
            ).fetchone()
            assert classroom is not None
            assert classroom[1] == "Parity Classroom"

            note = connection.execute(
                sa.text("SELECT id, note FROM teacher_notes WHERE teacher_id = :uid"),
                {"uid": user_id},
            ).fetchone()
            assert note is not None
            assert note[1] == "Downgrade-parity note"
    finally:
        engine.dispose()


def test_downgrade_preserves_user_self_owned_rows_when_outbox_pending(tmp_path, monkeypatch):
    url = _sqlite_url(tmp_path / "downgrade-outbox-pending.sqlite")
    config = _alembic_config(url, monkeypatch)
    command.upgrade(config, "head")
    engine = sa.create_engine(url)
    try:
        with engine.begin() as connection:
            user_id = connection.execute(
                sa.text(
                    "INSERT INTO users (email, password_hash, full_name, is_active, role) "
                    "VALUES ('keep-pending@example.test', 'unused', 'Keep Pending', 1, 'student') "
                    "RETURNING id"
                )
            ).scalar_one()

            connection.execute(
                sa.text(
                    "INSERT INTO classrooms (name, teacher_user_id, created_at) "
                    "VALUES ('Pending Classroom', :user_id, '2026-01-01 00:00:00+00')"
                ).bindparams(user_id=user_id)
            )

            connection.execute(
                sa.text(
                    "INSERT INTO email_verification_tokens "
                    "(user_id, token_hash, expires_at) "
                    "VALUES (:uid, :hash, '2030-01-01 00:00:00+00')"
                ).bindparams(uid=user_id, hash="a" * 64)
            )
            connection.execute(
                sa.text(
                    "INSERT INTO email_notification_outbox "
                    "(event_key, notification_type, recipient_user_id, recipient_email, subject, text_body, state, attempt_count) "
                    "VALUES ('keep-pending-event', 'email_verification', :uid, 'keep@example.test', 'Keep', 'body', 'pending', 0)"
                ).bindparams(uid=user_id)
            )
    finally:
        engine.dispose()

    command.downgrade(config, "0007_enrollment_requests")
    engine = sa.create_engine(url)
    try:
        with engine.begin() as connection:
            assert (
                connection.scalar(
                    sa.text("SELECT id FROM users WHERE id = :uid").bindparams(uid=user_id),
                )
                is not None
            )
            assert (
                connection.scalar(
                    sa.text("SELECT id FROM classrooms WHERE teacher_user_id = :uid").bindparams(
                        uid=user_id
                    ),
                )
                is not None
            )

        # Email tables are removed by the downgrade (verified via inspector).
        inspector = inspect(engine)
        assert not inspector.has_table("email_verification_tokens")
        assert not inspector.has_table("email_notification_outbox")
    finally:
        engine.dispose()


def test_downgrade_preserves_user_self_owned_rows_when_outbox_claimed(tmp_path, monkeypatch):
    url = _sqlite_url(tmp_path / "downgrade-outbox-claimed.sqlite")
    config = _alembic_config(url, monkeypatch)
    command.upgrade(config, "head")
    engine = sa.create_engine(url)
    try:
        with engine.begin() as connection:
            user_id = connection.execute(
                sa.text(
                    "INSERT INTO users (email, password_hash, full_name, is_active, role) "
                    "VALUES ('keep-claimed@example.test', 'unused', 'Keep Claimed', 1, 'student') "
                    "RETURNING id"
                )
            ).scalar_one()

            connection.execute(
                sa.text(
                    "INSERT INTO classrooms (name, teacher_user_id, created_at) "
                    "VALUES ('Claimed Classroom', :user_id, '2026-01-01 00:00:00+00')"
                ).bindparams(user_id=user_id)
            )

            connection.execute(
                sa.text(
                    "INSERT INTO email_verification_tokens "
                    "(user_id, token_hash, expires_at) "
                    "VALUES (:uid, :hash, '2030-01-01 00:00:00+00')"
                ).bindparams(uid=user_id, hash="b" * 64)
            )
            connection.execute(
                sa.text(
                    "INSERT INTO email_notification_outbox "
                    "(event_key, notification_type, recipient_user_id, recipient_email, subject, text_body, state, attempt_count, lease_expires_at, lease_token) "
                    "VALUES ('claimed-event', 'email_verification', :uid, 'claimed@example.test', 'Claimed', 'body', 'sending', 1, '2026-01-01 00:00:00+00', '00000000-0000-0000-0000-000000000000')"
                ).bindparams(uid=user_id)
            )
    finally:
        engine.dispose()

    command.downgrade(config, "0007_enrollment_requests")
    engine = sa.create_engine(url)
    try:
        with engine.begin() as connection:
            assert (
                connection.scalar(
                    sa.text("SELECT id FROM users WHERE id = :uid").bindparams(uid=user_id),
                )
                is not None
            )
            assert (
                connection.scalar(
                    sa.text("SELECT id FROM classrooms WHERE teacher_user_id = :uid").bindparams(
                        uid=user_id
                    ),
                )
                is not None
            )

        # Email tables are removed by the downgrade (verified via inspector).
        inspector = inspect(engine)
        assert not inspector.has_table("email_verification_tokens")
        assert not inspector.has_table("email_notification_outbox")
    finally:
        engine.dispose()
