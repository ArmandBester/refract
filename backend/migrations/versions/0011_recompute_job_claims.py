"""Add claim fields so only one worker runs a bulk recompute job.

Revision ID: 0011_recompute_job_claims
Revises: 0010_saved_analysis_version
Create Date: 2026-12-24
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011_recompute_job_claims"
down_revision: str | None = "0010_saved_analysis_version"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "saved_analysis_recompute_jobs",
        sa.Column("claim_token", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "saved_analysis_recompute_jobs",
        sa.Column("claimed", sa.Boolean(), server_default=sa.false(), nullable=False),
    )


def downgrade() -> None:
    op.drop_column("saved_analysis_recompute_jobs", "claimed")
    op.drop_column("saved_analysis_recompute_jobs", "claim_token")
