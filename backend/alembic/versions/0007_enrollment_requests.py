"""Add enrollment_requests table for classroom enrollment workflow.

Revision ID: 0007_enrollment_requests
Revises: 0006_assessment_attempt_counts
Create Date: 2026-10-21 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect, text

revision = "0007_enrollment_requests"
down_revision = "0006_assessment_attempt_counts"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    tables = set(inspect(bind).get_table_names())
    if "enrollment_requests" not in tables:
        op.create_table(
            "enrollment_requests",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column(
                "student_id",
                sa.Integer(),
                sa.ForeignKey("student_profiles.id"),
                nullable=False,
                index=True,
            ),
            sa.Column(
                "classroom_id",
                sa.Integer(),
                sa.ForeignKey("classrooms.id"),
                nullable=False,
                index=True,
            ),
            sa.Column(
                "status",
                sa.String(16),
                nullable=False,
                server_default="pending",
                index=True,
            ),
            sa.Column(
                "requested_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
            sa.Column("responded_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column(
                "responded_by",
                sa.Integer(),
                sa.ForeignKey("users.id"),
                nullable=True,
            ),
            sa.Column("response_note", sa.Text(), nullable=True),
            sa.Column(
                "created_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            ),
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                onupdate=sa.func.now(),
                nullable=False,
            ),
            sa.UniqueConstraint("student_id", "classroom_id"),
        )


def downgrade() -> None:
    bind = op.get_bind()
    tables = set(inspect(bind).get_table_names())
    if "enrollment_requests" in tables:
        op.drop_table("enrollment_requests")
