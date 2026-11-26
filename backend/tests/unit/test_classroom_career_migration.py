from pathlib import Path

import sqlalchemy as sa
from alembic.config import Config
from sqlalchemy import inspect

from alembic import command
from app.config import settings

BACKEND_ROOT = Path(__file__).resolve().parents[2]


def _migration_config(database_url: str, monkeypatch) -> Config:
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_ROOT / "alembic"))
    monkeypatch.setattr(settings, "database_url", database_url)
    return config


def _create_pre_0009_schema(
    engine,
    *,
    career_role_column: bool,
    role_index: bool = False,
    career_role_fk: bool = True,
) -> None:
    metadata = sa.MetaData()
    sa.Table("users", metadata, sa.Column("id", sa.Integer(), primary_key=True))
    sa.Table("career_roles", metadata, sa.Column("id", sa.Integer(), primary_key=True))
    classrooms = sa.Table(
        "classrooms",
        metadata,
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("teacher_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        *(
            [
                sa.Column(
                    "career_role_id",
                    sa.Integer(),
                    sa.ForeignKey("career_roles.id") if career_role_fk else None,
                    nullable=True,
                )
            ]
            if career_role_column
            else []
        ),
    )
    if career_role_column and role_index:
        sa.Index("ix_legacy_classrooms_career_role", classrooms.c.career_role_id)
    metadata.create_all(engine)


def test_migration_adds_missing_career_role_column_and_constraints(tmp_path, monkeypatch):
    database_url = f"sqlite:///{tmp_path / 'missing-column.sqlite'}"
    config = _migration_config(database_url, monkeypatch)
    engine = sa.create_engine(database_url)
    try:
        _create_pre_0009_schema(engine, career_role_column=False)
    finally:
        engine.dispose()

    command.stamp(config, "0009_teacher_approval")
    command.upgrade(config, "head")

    engine = sa.create_engine(database_url)
    try:
        inspector = inspect(engine)
        assert "career_role_id" in {
            column["name"] for column in inspector.get_columns("classrooms")
        }
        assert any(
            foreign_key["constrained_columns"] == ["career_role_id"]
            and foreign_key["referred_table"] == "career_roles"
            for foreign_key in inspector.get_foreign_keys("classrooms")
        )
        assert sum(
            "career_role_id" in (index["column_names"] or [])
            for index in inspector.get_indexes("classrooms")
        ) == 1
    finally:
        engine.dispose()


def test_migration_reuses_existing_career_role_index(tmp_path, monkeypatch):
    database_url = f"sqlite:///{tmp_path / 'existing-index.sqlite'}"
    config = _migration_config(database_url, monkeypatch)
    engine = sa.create_engine(database_url)
    try:
        _create_pre_0009_schema(
            engine,
            career_role_column=True,
            role_index=True,
            career_role_fk=False,
        )
    finally:
        engine.dispose()

    command.stamp(config, "0009_teacher_approval")
    command.upgrade(config, "head")

    engine = sa.create_engine(database_url)
    try:
        inspector = inspect(engine)
        role_indexes = [
            index
            for index in inspector.get_indexes("classrooms")
            if "career_role_id" in (index["column_names"] or [])
        ]
        assert [index["name"] for index in role_indexes] == [
            "ix_legacy_classrooms_career_role"
        ]
        assert any(
            foreign_key["constrained_columns"] == ["career_role_id"]
            and foreign_key["referred_table"] == "career_roles"
            for foreign_key in inspector.get_foreign_keys("classrooms")
        )
    finally:
        engine.dispose()
