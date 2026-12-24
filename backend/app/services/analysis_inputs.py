"""Fingerprints of the table inputs each analysis actually reads."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from typing import Any

from app.stats.column_data import column_title
from app.stats.grouping import resolve_grouped_columns

TableColumns = list[dict[str, Any]]
TableRows = list[list[str | None]]


@dataclass
class _GroupedColumn:
    title: str
    group: str | None


def _two_group_column_indices(
    kind: str, columns: TableColumns, params: dict[str, Any]
) -> set[int] | None:
    if kind not in {"column", "grouped"}:
        return None
    try:
        group_a = int(params.get("group_a", 0))
        group_b = int(params.get("group_b", 1))
    except (TypeError, ValueError):
        return None
    if kind == "column":
        groups: list[tuple[int, ...]] = [(index,) for index in range(len(columns))]
    else:
        grouped_columns = [
            _GroupedColumn(
                title=column_title(column, index),
                group=column.get("group") if isinstance(column.get("group"), str) else None,
            )
            for index, column in enumerate(columns)
        ]
        groups = [group.column_indices for group in resolve_grouped_columns(grouped_columns)]
    if not (0 <= group_a < len(groups) and 0 <= group_b < len(groups)):
        return None
    return set(groups[group_a]) | set(groups[group_b])


def full_table_fingerprint(kind: str, columns: TableColumns, rows: TableRows) -> str:
    """Fingerprint the whole table content, excluding its name."""
    payload = {"kind": kind, "columns": columns, "rows": rows}
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def analysis_input_fingerprint(
    kind: str,
    columns: TableColumns,
    rows: TableRows,
    analysis_key: str,
    params: dict[str, Any],
) -> str:
    """Fingerprint the columns and cells an analysis reads.

    All analyses read every column and row except a two-group comparison, which
    reads the rows of its selected groups only. Column headers stay in the
    fingerprint because most result views echo the column list.
    """
    if analysis_key == "two-group":
        selected = _two_group_column_indices(kind, columns, params)
        if selected is not None:
            ordered = sorted(selected)
            rows = [[row[index] if index < len(row) else None for index in ordered] for row in rows]
    return full_table_fingerprint(kind, columns, rows)
