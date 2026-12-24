"""Store previous snapshots for undoing a bulk stale recompute.

Revision ID: 0007_saved_recompute_batches
Revises: 0006_saved_analyses
Create Date: 2026-12-24
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0007_saved_recompute_batches"
down_revision: str | None = "0006_saved_analyses"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "saved_analysis_recompute_batches",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "table_id",
            sa.Integer(),
            sa.ForeignKey("tables.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("entries", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_saved_analysis_recompute_batches_table_id",
        "saved_analysis_recompute_batches",
        ["table_id"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index(
        "ix_saved_analysis_recompute_batches_table_id",
        table_name="saved_analysis_recompute_batches",
    )
    op.drop_table("saved_analysis_recompute_batches")
