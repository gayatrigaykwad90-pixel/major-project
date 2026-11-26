"""Add persisted email verification state and notification delivery tables.

Revision ID: 0008_email_delivery_infrastructure
Revises: 0007_enrollment_requests
Create Date: 2026-10-23

The initial revision creates tables from live model metadata.  Consequently a
fresh upgrade may already have some or all of these objects before this
revision runs.  Existing objects are validated; missing tables/indexes are
created, while incompatible or incomplete pre-existing tables fail loudly.
"""

import re

import sqlalchemy as sa
from sqlalchemy import inspect

from alembic import op

revision = "0008_email_delivery_infrastructure"
down_revision = "0007_enrollment_requests"
branch_labels = None
depends_on = None


_TOKEN_INDEXES = (
    ("ix_email_verification_tokens_user_id", ("user_id",), False, None),
    ("ix_email_verification_tokens_user_expiry", ("user_id", "expires_at"), False, None),
    (
        "uq_email_verification_tokens_one_unconsumed_per_user",
        ("user_id",),
        True,
        "consumed_at IS NULL",
    ),
)
_OUTBOX_INDEXES = (
    ("ix_email_notification_outbox_recipient_user_id", ("recipient_user_id",), False, None),
    ("ix_email_notification_outbox_ready", ("state", "next_attempt_at", "created_at"), False, None),
    ("ix_email_notification_outbox_lease", ("state", "lease_expires_at"), False, None),
)


def _token_table() -> sa.Table:
    metadata = sa.MetaData()
    sa.Table("users", metadata, sa.Column("id", sa.Integer(), primary_key=True))
    return sa.Table(
        "email_verification_tokens",
        metadata,
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("token_hash", name="uq_email_verification_tokens_hash"),
        sa.CheckConstraint("length(token_hash) = 64", name="ck_email_verification_tokens_hash_length"),
    )


def _outbox_table() -> sa.Table:
    metadata = sa.MetaData()
    sa.Table("users", metadata, sa.Column("id", sa.Integer(), primary_key=True))
    return sa.Table(
        "email_notification_outbox",
        metadata,
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("event_key", sa.String(255), nullable=False),
        sa.Column("notification_type", sa.String(64), nullable=False),
        sa.Column("recipient_user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("recipient_email", sa.String(320), nullable=False),
        sa.Column("subject", sa.String(255), nullable=False),
        sa.Column("text_body", sa.Text(), nullable=False),
        sa.Column("html_body", sa.Text()),
        sa.Column("state", sa.String(24), server_default="pending", nullable=False),
        sa.Column("attempt_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True)),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True)),
        sa.Column("lease_token", sa.String(36)),
        sa.Column("last_error", sa.String(120)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("event_key", name="uq_email_notification_outbox_event_key"),
        sa.CheckConstraint(
            "state IN ('pending', 'sending', 'sent', 'retryable', 'permanently_failed', 'cancelled')",
            name="ck_email_notification_outbox_state",
        ),
        sa.CheckConstraint("attempt_count >= 0", name="ck_email_notification_outbox_attempt_count"),
    )


def _normalize_sql(value: object) -> str:
    result = re.sub(r"[\s\"`\[\]]+", "", str(value).lower())
    # Remove PostgreSQL ::text and ::type casts so CHECK constraint predicates
    # compare equally regardless of whether the dialect adds an explicit cast.
    result = re.sub(r"::[a-z_][a-z_0-9]*(?:\(\d+\))?", "", result)
    while len(result) > 1 and result[0] == "(" and result[-1] == ")":
        result = result[1:-1]
    return result


def _normalize_default(value: object | None) -> str | None:
    if value is None:
        return None
    normalized = re.sub(r"::[a-z_][a-z_0-9]*(?:\(\d+\))?", "", _normalize_sql(value))
    normalized = normalized.strip("'")
    # Strip PostgreSQL nextval() patterns for serial/auto-increment primary keys
    # These are handled separately by checking sequence ownership
    normalized = re.sub(r"nextval\('\\?[a-z_][a-z_0-9_\-.]*'\)", "", normalized)
    if normalized in {"now()", "current_timestamp"}:
        return "current_timestamp"
    return normalized


def _is_owned_postgresql_sequence_default(
    bind,
    table: str,
    column: str,
    default: object | None,
) -> bool:
    if default is None:
        return False
    match = re.fullmatch(r"\s*nextval\('((?:[^']|'')*)'::regclass\)\s*", str(default), re.IGNORECASE)
    if match is None:
        return False

    sequence_name = match.group(1).replace("''", "'")
    owned_sequence_matches = bind.execute(
        sa.text(
            """
            SELECT sequence_name IS NOT NULL
                   AND to_regclass(:default_sequence) = to_regclass(sequence_name)
            FROM (
                SELECT pg_get_serial_sequence(
                    format('%I.%I', current_schema(), CAST(:table_name AS TEXT)),
                   CAST(:column_name AS TEXT)
                ) AS sequence_name
            ) AS owned
            """
        ),
        {
            "default_sequence": sequence_name,
            "table_name": table,
            "column_name": column,
        },
    ).scalar_one()
    return bool(owned_sequence_matches)


def _assert_column(table: str, expected: sa.Column, actual: dict) -> None:
    actual_type = actual["type"]
    expected_type = expected.type
    compatible = actual_type._type_affinity is expected_type._type_affinity
    if isinstance(expected_type, sa.Text):
        compatible = isinstance(actual_type, sa.Text)
    elif isinstance(expected_type, sa.String):
        compatible = isinstance(actual_type, sa.String) and not isinstance(actual_type, sa.Text)
        compatible = compatible and actual_type.length == expected_type.length
    elif isinstance(expected_type, sa.DateTime) and actual_type._type_affinity is sa.DateTime:
        # SQLite does not preserve the timezone flag in its declared type;
        # PostgreSQL does, and must retain the timezone-aware column contract.
        compatible = (
            inspect(op.get_bind()).bind.dialect.name == "sqlite"
            or actual_type.timezone == expected_type.timezone
        )
    if not compatible:
        raise RuntimeError(
            f"Incompatible schema: {table}.{expected.name} has type {actual_type}; "
            f"expected {expected_type}."
        )
    if bool(actual["nullable"]) != bool(expected.nullable):
        raise RuntimeError(
            f"Incompatible schema: {table}.{expected.name} nullable={actual['nullable']}; "
            f"expected nullable={expected.nullable}."
        )
    expected_default = _normalize_default(expected.server_default.arg) if expected.server_default else None
    actual_default = _normalize_default(actual.get("default"))
    if expected_default != actual_default:
        bind = op.get_bind()
        is_integer_auto_increment_primary_key = (
            expected.primary_key
            and isinstance(expected_type, sa.Integer)
            and expected.autoincrement is not False
        )
        if not (
            bind.dialect.name == "postgresql"
            and expected_default is None
            and is_integer_auto_increment_primary_key
            and _is_owned_postgresql_sequence_default(
                bind,
                table,
                expected.name,
                actual.get("default"),
            )
        ):
            raise RuntimeError(
                f"Incompatible schema: {table}.{expected.name} default={actual_default!r}; "
                f"expected {expected_default!r}."
            )


def _assert_table(table: sa.Table) -> None:
    inspector = inspect(op.get_bind())
    name = table.name
    if not inspector.has_table(name):
        columns = [column._copy() for column in table.columns]
        constraints = [constraint._copy() for constraint in list(table.constraints)]
        op.create_table(name, *columns, *constraints)
        inspector = inspect(op.get_bind())

    actual_columns = {column["name"]: column for column in inspector.get_columns(name)}
    missing = [column.name for column in table.columns if column.name not in actual_columns]
    if missing:
        raise RuntimeError(
            f"Incompatible partial schema: {name} is missing required columns: {', '.join(missing)}."
        )
    for column in table.columns:
        _assert_column(name, column, actual_columns[column.name])

    primary_key = inspector.get_pk_constraint(name).get("constrained_columns") or []
    expected_primary_key = [column.name for column in table.primary_key.columns]
    if primary_key != expected_primary_key:
        raise RuntimeError(
            f"Incompatible schema: {name} primary key is {primary_key}; expected {expected_primary_key}."
        )

    actual_foreign_keys = {
        (tuple(fk["constrained_columns"]), fk["referred_table"], tuple(fk["referred_columns"]),
         (fk.get("options") or {}).get("ondelete", "").upper())
        for fk in inspector.get_foreign_keys(name)
    }
    expected_foreign_keys = {
        (tuple(fk.parent.name for fk in constraint.elements),
         constraint.elements[0].column.table.name,
         tuple(fk.column.name for fk in constraint.elements),
         (constraint.ondelete or "").upper())
        for constraint in table.foreign_key_constraints
    }
    if actual_foreign_keys != expected_foreign_keys:
        raise RuntimeError(f"Incompatible schema: {name} foreign keys do not match migration 0008.")

    actual_uniques = {tuple(item["column_names"]) for item in inspector.get_unique_constraints(name)}
    expected_uniques = {tuple(constraint.columns.keys()) for constraint in table.constraints
                        if isinstance(constraint, sa.UniqueConstraint)}
    if actual_uniques != expected_uniques:
        raise RuntimeError(f"Incompatible schema: {name} unique constraints do not match migration 0008.")

    actual_checks = {
        _normalize_sql(item["sqltext"]) for item in inspector.get_check_constraints(name)
    }
    expected_checks = {
        _normalize_sql(constraint.sqltext) for constraint in table.constraints
        if isinstance(constraint, sa.CheckConstraint)
    }
    if actual_checks != expected_checks:
        raise RuntimeError(
            f"Incompatible schema: {name} check constraints do not match migration 0008. "
            f"Actual: {sorted(actual_checks)}; expected: {sorted(expected_checks)}."
        )

def _index_matches(
    existing: dict,
    *,
    columns: tuple[str, ...],
    unique: bool,
    predicate: str | None,
    dialect: str,
) -> bool:
    options = existing.get("dialect_options") or {}
    actual_predicate = options.get(f"{dialect}_where")
    if (
        tuple(existing.get("column_names") or ()) != columns
        or bool(existing.get("unique")) != unique
        or _normalize_sql(actual_predicate if actual_predicate is not None else "")
        != _normalize_sql(predicate if predicate is not None else "")
    ):
        return False

    if dialect == "postgresql":
        # PGInspector omits default btree/ASC/default-opclass values, but
        # reports non-default access methods, opclasses, sort orders, INCLUDE
        # columns, storage options, and null semantics. These would change the
        # expected index definition, so do not accept them as equivalent.
        if existing.get("expressions") or existing.get("column_sorting"):
            return False
        if options.get("postgresql_using") not in (None, "btree"):
            return False
        if any(options.get(key) for key in (
            "postgresql_ops",
            "postgresql_include",
            "postgresql_with",
            "postgresql_nulls_not_distinct",
            "postgresql_invalid",
        )):
            return False
    return True


def _ensure_indexes(table_name: str, indexes: tuple[tuple[str, tuple[str, ...], bool, str | None], ...]) -> None:
    dialect = op.get_bind().dialect.name
    if dialect not in {"sqlite", "postgresql"}:
        raise RuntimeError(f"Migration 0008 supports SQLite and PostgreSQL, not {dialect!r}.")
    for name, columns, unique, predicate in indexes:
        current = {item["name"]: item for item in inspect(op.get_bind()).get_indexes(table_name)}
        existing = current.get(name)
        if existing is not None:
            if not _index_matches(
                existing,
                columns=columns,
                unique=unique,
                predicate=predicate,
                dialect=dialect,
            ):
                raise RuntimeError(f"Incompatible schema: index {name} does not match migration 0008.")
            continue

        if unique and predicate == "consumed_at IS NULL":
            duplicate = op.get_bind().execute(sa.text(
                f"SELECT user_id FROM {table_name} "
                "WHERE consumed_at IS NULL GROUP BY user_id HAVING COUNT(*) > 1 LIMIT 1"
            )).first()
            if duplicate is not None:
                raise RuntimeError(
                    "Incompatible schema: email_verification_tokens contains multiple "
                    "unconsumed tokens for one user; migration 0008 cannot create its unique index."
                )

        op.create_index(
            name,
            table_name,
            list(columns),
            unique=unique,
            **({f"{dialect}_where": sa.text(predicate)} if predicate else {}),
        )


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name not in {"sqlite", "postgresql"}:
        raise RuntimeError(f"Migration 0008 supports SQLite and PostgreSQL, not {bind.dialect.name!r}.")
    inspector = inspect(bind)
    if not inspector.has_table("users"):
        raise RuntimeError("Cannot apply migration 0008: required users table is missing.")
    user_columns = {column["name"]: column for column in inspector.get_columns("users")}
    verified_column = sa.Column("email_verified_at", sa.DateTime(timezone=True), nullable=True)
    if "email_verified_at" not in user_columns:
        op.add_column("users", verified_column)
        user_columns = {column["name"]: column for column in inspect(bind).get_columns("users")}
    _assert_column("users", verified_column, user_columns["email_verified_at"])

    token_table = _token_table()
    outbox_table = _outbox_table()
    _assert_table(token_table)
    _ensure_indexes(token_table.name, _TOKEN_INDEXES)
    _assert_table(outbox_table)
    _ensure_indexes(outbox_table.name, _OUTBOX_INDEXES)


def downgrade() -> None:
    """Drop email delivery schema and data; downgrade is intentionally destructive."""
    bind = op.get_bind()
    inspector = inspect(bind)
    if inspector.has_table("email_notification_outbox"):
        for index in _OUTBOX_INDEXES:
            if index[0] in {item["name"] for item in inspect(bind).get_indexes("email_notification_outbox")}:
                op.drop_index(index[0], table_name="email_notification_outbox")
        op.drop_table("email_notification_outbox")
    inspector = inspect(bind)
    if inspector.has_table("email_verification_tokens"):
        for index in _TOKEN_INDEXES:
            if index[0] in {item["name"] for item in inspect(bind).get_indexes("email_verification_tokens")}:
                op.drop_index(index[0], table_name="email_verification_tokens")
        op.drop_table("email_verification_tokens")
    if inspect(bind).has_table("users") and "email_verified_at" in {
        column["name"] for column in inspect(bind).get_columns("users")
    }:
        op.drop_column("users", "email_verified_at")
