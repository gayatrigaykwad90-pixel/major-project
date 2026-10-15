"""Add ``documents.size_bytes`` for cumulative per-owner upload quotas.

The per-student storage quota sums ``size_bytes``; rows created before this
migration report ``0`` because their payload size was never recorded.
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0005_upload_quotas"
down_revision = "0004_assessment_proctoring"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    tables = set(inspect(bind).get_table_names())
    if "documents" in tables:
        columns = {row["name"] for row in inspect(bind).get_columns("documents")}
        if "size_bytes" not in columns:
            op.add_column("documents", sa.Column("size_bytes", sa.BigInteger(),
                                                  nullable=False, server_default="0"))


def downgrade() -> None:
    bind = op.get_bind()
    tables = set(inspect(bind).get_table_names())
    if "documents" in tables:
        columns = {row["name"] for row in inspect(bind).get_columns("documents")}
        if "size_bytes" in columns:
            op.drop_column("documents", "size_bytes")