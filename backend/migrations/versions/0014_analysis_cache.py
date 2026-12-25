"""Add a content-addressed cache for analysis results.

Revision ID: 0014_analysis_cache
Revises: 0013_recompute_job_cancel
Create Date: 2026-12-25
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0014_analysis_cache"
down_revision: str | None = "0013_recompute_job_cancel"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "analysis_cache",
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("analysis_key", sa.String(length=64), nullable=False),
        sa.Column("result", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "last_used_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("content_hash"),
    )
    op.create_index(
        "ix_analysis_cache_last_used_at", "analysis_cache", ["last_used_at"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_analysis_cache_last_used_at", table_name="analysis_cache")
    op.drop_table("analysis_cache")
