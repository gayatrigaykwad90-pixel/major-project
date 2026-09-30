"""Create the EduGraph relational system of record.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-08-21
"""
from alembic import op
from app.database import Base
import app.models

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None

def upgrade() -> None:
    # The source-of-truth table definitions live in app.models.  Keeping this
    # initial revision metadata-driven prevents the migration and ORM schemas
    # from drifting; later revisions should use explicit Alembic operations.
    Base.metadata.create_all(bind=op.get_bind())

def downgrade() -> None:
    Base.metadata.drop_all(bind=op.get_bind())
