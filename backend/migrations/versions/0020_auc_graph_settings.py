"""Add per-table AUC graph settings.

Revision ID: 0020_auc_graph_settings
Revises: 0019_layouts
Create Date: 2027-01-02
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0020_auc_graph_settings"
down_revision: str | None = "0019_layouts"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("tables", sa.Column("auc_graph_settings", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("tables", "auc_graph_settings")