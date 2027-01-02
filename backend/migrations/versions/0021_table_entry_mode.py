"""Add table entry mode for summary-statistic data.

Revision ID: 0021_table_entry_mode
Revises: 0020_auc_graph_settings
Create Date: 2027-01-02
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0021_table_entry_mode"
down_revision: str | None = "0020_auc_graph_settings"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "tables",
        sa.Column("entry_mode", sa.String(length=16), nullable=False, server_default="raw"),
    )
    op.add_column("tables", sa.Column("summary_sd_kind", sa.String(length=8), nullable=True))


def downgrade() -> None:
    op.drop_column("tables", "summary_sd_kind")
    op.drop_column("tables", "entry_mode")
