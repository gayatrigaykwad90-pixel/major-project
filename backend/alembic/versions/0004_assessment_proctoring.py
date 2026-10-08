"""Add exam-mode proctoring: assessment policy fields and attempt events.

Tables from 0003_assessments stay intact; this migration only adds the
``assessment_events`` table plus ``fullscreen_required``,
``tab_switch_monitoring`` and ``max_violations`` on ``assessments``.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0004_assessment_proctoring"
down_revision = "0003_assessments"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    tables = set(inspect(bind).get_table_names())
    columns = {row["name"] for row in inspect(bind).get_columns("assessments")} if "assessments" in tables else set()
    if "assessments" in tables:
        if "fullscreen_required" not in columns:
            op.add_column("assessments", sa.Column("fullscreen_required", sa.Boolean(),
                                                   nullable=False, server_default=sa.true()))
        if "tab_switch_monitoring" not in columns:
            op.add_column("assessments", sa.Column("tab_switch_monitoring", sa.Boolean(),
                                                   nullable=False, server_default=sa.true()))
        if "max_violations" not in columns:
            op.add_column("assessments", sa.Column("max_violations", sa.Integer(), nullable=True))
    if "assessment_events" not in tables:
        op.create_table(
            "assessment_events",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("attempt_id", sa.Integer(), sa.ForeignKey("assessment_attempts.id"), nullable=False),
            sa.Column("event_type", sa.String(24), nullable=False),
            sa.Column("occurred_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("detail", sa.String(255), nullable=True),
        )
        op.create_index("ix_assessment_events_attempt_id", "assessment_events", ["attempt_id"])
        op.create_index("ix_assessment_events_event_type", "assessment_events", ["event_type"])


def downgrade() -> None:
    tables = set(inspect(op.get_bind()).get_table_names())
    if "assessment_events" in tables:
        op.drop_table("assessment_events")
    if "assessments" in tables:
        columns = {row["name"] for row in inspect(op.get_bind()).get_columns("assessments")}
        for name in ("max_violations", "tab_switch_monitoring", "fullscreen_required"):
            if name in columns:
                op.drop_column("assessments", name)
