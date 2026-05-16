"""initial schema with pgvector

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-05-14 00:00:00.000000
"""

from __future__ import annotations

from alembic import op

from app.db.models import Base

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    Base.metadata.create_all(bind)


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind)
