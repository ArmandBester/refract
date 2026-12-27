"""Add per-table ROC graph settings.

Revision ID: 0016_roc_graph_settings
Revises: 0015_saved_custom_equations
Create Date: 2026-12-27
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0016_roc_graph_settings"
down_revision: str | None = "0015_saved_custom_equations"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "tables",
        sa.Column("roc_graph_settings", sa.JSON(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("tables", "roc_graph_settings")
