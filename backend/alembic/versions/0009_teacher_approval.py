"""Add teacher registration approval state.

Revision ID: 0009_teacher_approval
Revises: 0008_email_delivery_infrastructure
"""

import sqlalchemy as sa
from sqlalchemy import inspect

from alembic import op

revision = "0009_teacher_approval"
down_revision = "0008_email_delivery_infrastructure"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    columns = {column["name"] for column in inspect(bind).get_columns("users")}
    foreign_keys = inspect(bind).get_foreign_keys("users")
    has_reviewer_fk = any(
        foreign_key["constrained_columns"] == ["approval_reviewed_by_id"]
        and foreign_key["referred_table"] == "users"
        for foreign_key in foreign_keys
    )
    with op.batch_alter_table("users") as batch:
        if "approval_status" not in columns:
            batch.add_column(
                sa.Column(
                    "approval_status",
                    sa.String(length=16),
                    server_default="approved",
                    nullable=False,
                )
            )
        if "approval_reviewed_at" not in columns:
            batch.add_column(sa.Column("approval_reviewed_at", sa.DateTime(timezone=True), nullable=True))
        if "approval_reviewed_by_id" not in columns:
            batch.add_column(sa.Column("approval_reviewed_by_id", sa.Integer(), nullable=True))
        if not has_reviewer_fk:
            batch.create_foreign_key(
                "fk_users_approval_reviewed_by_id_users",
                "users",
                ["approval_reviewed_by_id"],
                ["id"],
                ondelete="SET NULL",
            )


def downgrade() -> None:
    bind = op.get_bind()
    columns = {column["name"] for column in inspect(bind).get_columns("users")}
    if not {"approval_status", "approval_reviewed_at", "approval_reviewed_by_id"} & columns:
        return
    foreign_keys = inspect(bind).get_foreign_keys("users")
    has_reviewer_fk = any(
        foreign_key["constrained_columns"] == ["approval_reviewed_by_id"]
        and foreign_key["referred_table"] == "users"
        for foreign_key in foreign_keys
    )
    with op.batch_alter_table("users") as batch:
        if has_reviewer_fk:
            batch.drop_constraint("fk_users_approval_reviewed_by_id_users", type_="foreignkey")
        for column in ("approval_reviewed_by_id", "approval_reviewed_at", "approval_status"):
            if column in columns:
                batch.drop_column(column)
