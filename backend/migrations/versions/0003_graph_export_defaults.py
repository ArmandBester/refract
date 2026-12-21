"""Add per-table graph export defaults.

Revision ID: 0003_graph_export_defaults
Revises: 0002_tables
Create Date: 2026-12-21
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_graph_export_defaults"
down_revision: str | None = "0002_tables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "tables",
        sa.Column("graph_export_defaults", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("tables", "graph_export_defaults")
