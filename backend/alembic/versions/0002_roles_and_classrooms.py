"""Add account roles and classroom-scoped teacher notes."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0002_roles_and_classrooms"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)
    tables = set(inspector.get_table_names())
    if "users" in tables and "role" not in {c["name"] for c in inspector.get_columns("users")}:
        op.add_column("users", sa.Column("role", sa.String(32), server_default="student", nullable=False))
    if "classrooms" not in tables:
        op.create_table("classrooms",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("name", sa.String(255), nullable=False),
            sa.Column("teacher_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
        op.create_index("ix_classrooms_teacher_user_id", "classrooms", ["teacher_user_id"])
    tables = set(inspect(bind).get_table_names())
    if "student_profiles" in tables and "classroom_id" not in {c["name"] for c in inspect(bind).get_columns("student_profiles")}:
        with op.batch_alter_table("student_profiles") as batch:
            batch.add_column(sa.Column("classroom_id", sa.Integer(), nullable=True))
            batch.create_foreign_key("fk_student_profiles_classroom_id", "classrooms", ["classroom_id"], ["id"])
        op.create_index("ix_student_profiles_classroom_id", "student_profiles", ["classroom_id"])
    if "teacher_notes" not in tables:
        op.create_table("teacher_notes",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("teacher_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("student_id", sa.Integer(), sa.ForeignKey("student_profiles.id"), nullable=False),
            sa.Column("skill_id", sa.Integer(), sa.ForeignKey("skills.id"), nullable=True),
            sa.Column("note", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
        op.create_index("ix_teacher_notes_teacher_id", "teacher_notes", ["teacher_id"])
        op.create_index("ix_teacher_notes_student_id", "teacher_notes", ["student_id"])


def downgrade() -> None:
    bind = op.get_bind()
    tables = set(inspect(bind).get_table_names())
    if "teacher_notes" in tables:
        op.drop_table("teacher_notes")
    if "student_profiles" in tables and "classroom_id" in {c["name"] for c in inspect(bind).get_columns("student_profiles")}:
        op.drop_index("ix_student_profiles_classroom_id", table_name="student_profiles")
        op.drop_constraint("fk_student_profiles_classroom_id", "student_profiles", type_="foreignkey")
        op.drop_column("student_profiles", "classroom_id")
    if "classrooms" in tables:
        op.drop_table("classrooms")
    if "users" in tables and "role" in {c["name"] for c in inspect(bind).get_columns("users")}:
        op.drop_column("users", "role")
