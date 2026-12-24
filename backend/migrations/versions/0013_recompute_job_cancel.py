"""Add a cancel flag for running bulk recompute jobs.

Revision ID: 0013_recompute_job_cancel
Revises: 0012_recompute_job_skipped
Create Date: 2026-12-24
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0013_recompute_job_cancel"
down_revision: str | None = "0012_recompute_job_skipped"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "saved_analysis_recompute_jobs",
        sa.Column(
            "cancel_requested", sa.Boolean(), server_default=sa.false(), nullable=False
        ),
    )


def downgrade() -> None:
    op.drop_column("saved_analysis_recompute_jobs", "cancel_requested")
