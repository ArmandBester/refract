"""Add a version column to saved analyses for optimistic locking.

Revision ID: 0010_saved_analysis_version
Revises: 0009_recompute_jobs
Create Date: 2026-12-24
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0010_saved_analysis_version"
down_revision: str | None = "0009_recompute_jobs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "saved_analyses",
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("saved_analyses", "version")
