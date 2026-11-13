import importlib.util
from pathlib import Path

import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy import inspect

BACKEND_ROOT = Path(__file__).resolve().parents[2]
MIGRATION_PATH = BACKEND_ROOT / "alembic/versions/0009_teacher_approval.py"
MIGRATION_SPEC = importlib.util.spec_from_file_location("migration_0009", MIGRATION_PATH)
assert MIGRATION_SPEC is not None and MIGRATION_SPEC.loader is not None
migration_0009 = importlib.util.module_from_spec(MIGRATION_SPEC)
MIGRATION_SPEC.loader.exec_module(migration_0009)


def _legacy_users_table(engine):
    with engine.begin() as connection:
        connection.exec_driver_sql(
            "CREATE TABLE users ("
            "id INTEGER PRIMARY KEY, email VARCHAR(320) NOT NULL UNIQUE, "
            "password_hash VARCHAR(255) NOT NULL, full_name VARCHAR(255) NOT NULL, "
            "is_active BOOLEAN NOT NULL DEFAULT 1, role VARCHAR(32) NOT NULL DEFAULT 'student', "
            "email_verified_at DATETIME, created_at DATETIME NOT NULL, updated_at DATETIME NOT NULL)"
        )
        connection.exec_driver_sql(
            "INSERT INTO users (id,email,password_hash,full_name,role,created_at,updated_at) "
            "VALUES (1,'legacy-teacher@example.test','hashed','Legacy Teacher','teacher',"
            "'2026-01-01','2026-01-01'),"
            "(2,'legacy-admin@example.test','hashed','Legacy Admin','placement_admin',"
            "'2026-01-01','2026-01-01')"
        )


def _run_migration(engine, migration):
    with engine.begin() as connection:
        context = MigrationContext.configure(connection)
        with Operations.context(context):
            migration()


def test_teacher_approval_migration_preserves_accounts_and_defaults_existing_users(tmp_path):
    engine = sa.create_engine(f"sqlite:///{tmp_path / 'teacher-approval.sqlite'}")
    try:
        _legacy_users_table(engine)
        _run_migration(engine, migration_0009.upgrade)

        with engine.connect() as connection:
            inspector = inspect(connection)
            columns = {column["name"]: column for column in inspector.get_columns("users")}
            assert columns["approval_status"]["nullable"] is False
            assert columns["approval_reviewed_at"]["nullable"] is True
            assert columns["approval_reviewed_by_id"]["nullable"] is True
            fk = next(
                row for row in inspector.get_foreign_keys("users")
                if row["constrained_columns"] == ["approval_reviewed_by_id"]
            )
            assert fk["referred_table"] == "users"
            rows = connection.execute(
                sa.text("SELECT id,email,role,approval_status FROM users ORDER BY id")
            ).all()
            assert rows == [
                (1, "legacy-teacher@example.test", "teacher", "approved"),
                (2, "legacy-admin@example.test", "placement_admin", "approved"),
            ]

        _run_migration(engine, migration_0009.downgrade)
        with engine.connect() as connection:
            columns = {column["name"] for column in inspect(connection).get_columns("users")}
            assert not {"approval_status", "approval_reviewed_at", "approval_reviewed_by_id"} & columns
            assert connection.scalar(sa.text("SELECT COUNT(*) FROM users")) == 2
    finally:
        engine.dispose()
