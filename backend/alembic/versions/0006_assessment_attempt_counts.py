"""Add assessment_attempt_counts table for submitted-attempt limits.

Revision ID: 0006_assessment_attempt_counts
Revises: 0005_upload_quotas
Create Date: 2026-10-17 00:00:00.000000
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect, text

revision = "0006_assessment_attempt_counts"
down_revision = "0005_upload_quotas"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    tables = set(inspect(bind).get_table_names())
    if "assessment_attempt_counts" not in tables:
        op.create_table(
            "assessment_attempt_counts",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column(
                "assessment_id",
                sa.Integer(),
                sa.ForeignKey("assessments.id"),
                nullable=False,
            ),
            sa.Column(
                "student_id",
                sa.Integer(),
                sa.ForeignKey("student_profiles.id"),
                nullable=False,
            ),
            sa.Column(
                "submitted_attempt_count",
                sa.Integer(),
                nullable=False,
                server_default="0",
            ),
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
            # Inline UniqueConstraint (not op.create_unique_constraint) so the
            # table can also be created on SQLite, matching 0003_assessments.
            sa.UniqueConstraint("assessment_id", "student_id"),
        )
        op.create_index(
            "ix_assessment_attempt_counts_assessment_id",
            "assessment_attempt_counts",
            ["assessment_id"],
        )
        op.create_index(
            "ix_assessment_attempt_counts_student_id",
            "assessment_attempt_counts",
            ["student_id"],
        )

        # Backfill counters from graded attempts that already exist.
        # Runs only when the table was just created, so re-running
        # upgrade() stays idempotent. Uses INSERT..SELECT so both
        # SQLite and PostgreSQL are supported without ORM access.
        op.execute(
            text(
                """
                INSERT INTO assessment_attempt_counts
                    (assessment_id, student_id, submitted_attempt_count)
                SELECT assessment_id, student_id, COUNT(*) AS cnt
                FROM assessment_attempts
                WHERE status = 'graded'
                GROUP BY assessment_id, student_id
                """
            )
        )


def downgrade() -> None:
    bind = op.get_bind()
    tables = set(inspect(bind).get_table_names())
    if "assessment_attempt_counts" in tables:
        op.drop_table("assessment_attempt_counts")
