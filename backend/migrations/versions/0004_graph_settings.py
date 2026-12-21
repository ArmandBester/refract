"""Add per-table graph settings.

Revision ID: 0004_graph_settings
Revises: 0003_graph_export_defaults
Create Date: 2026-12-21
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_graph_settings"
down_revision: str | None = "0003_graph_export_defaults"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "tables",
        sa.Column("graph_settings", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("tables", "graph_settings")
