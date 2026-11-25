"""Add career_role_id to classrooms (compatibility migration)."""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa

revision: str = "0874732da462"
down_revision: Union[str, Sequence[str], None] = "0009_teacher_approval"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


from sqlalchemy import inspect
def upgrade() -> None:
    bind = op.get_bind()
    inspector = inspect(bind)

    # Check if career_role_id column already exists in classrooms
    classrooms_cols = {c["name"] for c in inspector.get_columns("classrooms")}

    if "career_role_id" in classrooms_cols:
        # Column exists — ensure index and foreign key exist
        existing_indexes = {
            idx["name"]: idx["column_names"]
            for idx in inspector.get_indexes("classrooms")
        }

        # Create the index if missing
        fk_index_name = op.f("ix_classrooms_career_role_id")
        idx_name = None
        for name, cols in existing_indexes.items():
            if "career_role_id" in cols and name != "pk":
                idx_name = name
                break
        if idx_name != fk_index_name:
            op.create_index(fk_index_name, "classrooms", ["career_role_id"], unique=False)

        # Check the actual foreign key and create it only if missing
        existing_fks = inspector.get_foreign_keys("classrooms")
        fk_exists = any(
            fk["constrained_columns"] == ["career_role_id"]
            and fk["referred_table"] == "career_roles"
            for fk in existing_fks
        )
        if not fk_exists:
            # Use SQLite-compatible batch alter table to create the FK
            with op.batch_alter_table("classrooms") as batch_op:
                batch_op.create_foreign_key(
                    "fk_classrooms_career_role_id", "classrooms", "career_roles",
                    ["career_role_id"], ["id"]
                )
    else:
        # Column is truly missing — add it (original behavior)
        # SQLite does not support ALTER ... ADD CONSTRAINT, so add FK inside batch mode
        with op.batch_alter_table("classrooms") as batch_op:
            batch_op.add_column(sa.Column("career_role_id", sa.Integer(), nullable=True))
            batch_op.create_index(batch_op.f("ix_classrooms_career_role_id"), ["career_role_id"], unique=False)
            batch_op.create_foreign_key("fk_classrooms_career_role_id", "classrooms", "career_roles", ["career_role_id"], ["id"])


def downgrade() -> None:
    # Intentionally non-destructive.
    # career_role_id, its foreign key, and its index are owned by revision 0001_initial_schema.py
    # and must not be dropped by this compatibility migration.
    #
    # If a user needs to remove career_role_id, they should revert to a point before
    # 0001_initial_schema.py created it, or use a custom migration.
    pass
