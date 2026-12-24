"""Recompute saved-analysis fingerprints from their input columns.

Revision ID: 0008_input_fingerprints
Revises: 0007_saved_recompute_batches
Create Date: 2026-12-24
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa
from alembic import op

from app.services.analysis_inputs import analysis_input_fingerprint, full_table_fingerprint

revision: str = "0008_input_fingerprints"
down_revision: str | None = "0007_saved_recompute_batches"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_QUERY = sa.text(
    "SELECT s.id, s.analysis_key, s.params, t.kind, t.columns, t.rows "
    "FROM saved_analyses s JOIN tables t ON t.id = s.table_id"
)
_UPDATE = sa.text("UPDATE saved_analyses SET table_fingerprint = :fingerprint WHERE id = :saved_id")


def _decode(value: Any, default: Any) -> Any:
    if isinstance(value, str):
        return json.loads(value)
    return default if value is None else value


def _rewrite(use_inputs: bool) -> None:
    bind = op.get_bind()
    for row in bind.execute(_QUERY).mappings().all():
        params = _decode(row["params"], {})
        columns = _decode(row["columns"], [])
        rows = _decode(row["rows"], [])
        if use_inputs:
            fingerprint = analysis_input_fingerprint(
                row["kind"], columns, rows, row["analysis_key"], params
            )
        else:
            fingerprint = full_table_fingerprint(row["kind"], columns, rows)
        bind.execute(_UPDATE, {"fingerprint": fingerprint, "saved_id": row["id"]})


def upgrade() -> None:
    _rewrite(use_inputs=True)


def downgrade() -> None:
    _rewrite(use_inputs=False)
