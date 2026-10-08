"""Add teacher assessments: questions, attempts, and answers (skill validation)."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0003_assessments"
down_revision = "0002_roles_and_classrooms"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    tables = set(inspect(bind).get_table_names())
    if "assessments" not in tables:
        op.create_table(
            "assessments",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("title", sa.String(255), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("skill_id", sa.Integer(), sa.ForeignKey("skills.id"), nullable=False),
            sa.Column("career_id", sa.Integer(), sa.ForeignKey("career_roles.id"), nullable=True),
            sa.Column("classroom_id", sa.Integer(), sa.ForeignKey("classrooms.id"), nullable=False),
            sa.Column("duration_minutes", sa.Integer(), nullable=True),
            sa.Column("passing_score", sa.Float(), nullable=False, server_default="60"),
            sa.Column("status", sa.String(16), nullable=False, server_default="draft"),
            sa.Column("created_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
        op.create_index("ix_assessments_skill_id", "assessments", ["skill_id"])
        op.create_index("ix_assessments_classroom_id", "assessments", ["classroom_id"])
        op.create_index("ix_assessments_status", "assessments", ["status"])
    tables = set(inspect(bind).get_table_names())
    if "assessment_questions" not in tables:
        op.create_table(
            "assessment_questions",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("assessment_id", sa.Integer(), sa.ForeignKey("assessments.id"), nullable=False),
            sa.Column("question_type", sa.String(16), nullable=False, server_default="multiple_choice"),
            sa.Column("prompt", sa.Text(), nullable=False),
            sa.Column("options", sa.JSON(), nullable=False),
            sa.Column("correct_option", sa.Integer(), nullable=False),
            sa.Column("difficulty", sa.String(8), nullable=False, server_default="medium"),
            sa.Column("marks", sa.Float(), nullable=False, server_default="1"),
            sa.Column("explanation", sa.Text(), nullable=True),
            sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        )
        op.create_index("ix_assessment_questions_assessment_id", "assessment_questions", ["assessment_id"])
    tables = set(inspect(bind).get_table_names())
    if "assessment_attempts" not in tables:
        op.create_table(
            "assessment_attempts",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("assessment_id", sa.Integer(), sa.ForeignKey("assessments.id"), nullable=False),
            sa.Column("student_id", sa.Integer(), sa.ForeignKey("student_profiles.id"), nullable=False),
            sa.Column("attempt_number", sa.Integer(), nullable=False),
            sa.Column("status", sa.String(16), nullable=False, server_default="in_progress"),
            sa.Column("auto_submitted", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("deadline_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("raw_score", sa.Float(), nullable=False, server_default="0"),
            sa.Column("max_score", sa.Float(), nullable=False, server_default="0"),
            sa.Column("percentage", sa.Float(), nullable=False, server_default="0"),
            sa.Column("passed", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("override_percentage", sa.Float(), nullable=True),
            sa.Column("override_reason", sa.Text(), nullable=True),
            sa.Column("overridden_by", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
            sa.Column("overridden_at", sa.DateTime(timezone=True), nullable=True),
            sa.UniqueConstraint("assessment_id", "student_id", "attempt_number"),
        )
        op.create_index("ix_assessment_attempts_assessment_id", "assessment_attempts", ["assessment_id"])
        op.create_index("ix_assessment_attempts_student_id", "assessment_attempts", ["student_id"])
    tables = set(inspect(bind).get_table_names())
    if "assessment_answers" not in tables:
        op.create_table(
            "assessment_answers",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("attempt_id", sa.Integer(), sa.ForeignKey("assessment_attempts.id"), nullable=False),
            sa.Column("question_id", sa.Integer(), sa.ForeignKey("assessment_questions.id"), nullable=False),
            sa.Column("answer", sa.String(64), nullable=True),
            sa.Column("is_correct", sa.Boolean(), nullable=True),
            sa.Column("marks_awarded", sa.Float(), nullable=True),
            sa.UniqueConstraint("attempt_id", "question_id"),
        )
        op.create_index("ix_assessment_answers_attempt_id", "assessment_answers", ["attempt_id"])


def downgrade() -> None:
    tables = set(inspect(op.get_bind()).get_table_names())
    if "assessment_answers" in tables:
        op.drop_table("assessment_answers")
    if "assessment_attempts" in tables:
        op.drop_table("assessment_attempts")
    if "assessment_questions" in tables:
        op.drop_table("assessment_questions")
    if "assessments" in tables:
        op.drop_table("assessments")
