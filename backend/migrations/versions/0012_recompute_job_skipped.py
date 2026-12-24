"""Track skipped saved analyses in bulk recompute jobs.

Revision ID: 0012_recompute_job_skipped
Revises: 0011_recompute_job_claims
Create Date: 2026-12-24
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0012_recompute_job_skipped"
down_revision: str | None = "0011_recompute_job_claims"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "saved_analysis_recompute_jobs",
        sa.Column("skipped", sa.Integer(), server_default=sa.text("0"), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("saved_analysis_recompute_jobs", "skipped")
