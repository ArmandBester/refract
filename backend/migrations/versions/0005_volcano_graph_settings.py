"""Add per-table volcano graph settings.

Revision ID: 0005_volcano_graph_settings
Revises: 0004_graph_settings
Create Date: 2026-12-22
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0005_volcano_graph_settings"
down_revision: str | None = "0004_graph_settings"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "tables",
        sa.Column("volcano_graph_settings", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("tables", "volcano_graph_settings")
