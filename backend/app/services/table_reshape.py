"""Change a table's kind and column roles into a new table snapshot."""

from __future__ import annotations

from typing import Any

from app.api.schemas import TableReshapeRequest
from app.stats.column_data import cell_at


class TableReshapeError(ValueError):
    """Raised when a reshape request cannot be applied to a table."""


def _source_indices(params: TableReshapeRequest, column_count: int) -> list[int]:
    indices = [entry.source_column_index for entry in params.columns]
    for index in indices:
        if index < 0 or index >= column_count:
            raise TableReshapeError(
                f"Column index {index} is outside the table ({column_count} columns)."
            )
    if len(set(indices)) != len(indices):
        raise TableReshapeError("Source columns cannot repeat.")
    if len(indices) != column_count:
        raise TableReshapeError(
            f"Every source column must be mapped exactly once ({column_count} columns)."
        )
    return indices


def _mapped_columns(
    columns: list[dict[str, Any]],
    params: TableReshapeRequest,
) -> list[dict[str, Any]]:
    mapped: list[dict[str, Any]] = []
    for entry in params.columns:
        title = entry.title.strip()
        if not title:
            raise TableReshapeError("Column title cannot be blank.")
        group = entry.group.strip() if entry.group is not None else ""
        column: dict[str, Any] = {
            "title": title,
            "role": entry.role,
            "group": group or None,
        }
        formula = columns[entry.source_column_index].get("formula")
        if formula is not None:
            column["formula"] = formula
        mapped.append(column)
    return mapped


def build_table_reshape(
    columns: list[dict[str, Any]],
    rows: list[list[str | None]],
    params: TableReshapeRequest,
) -> tuple[list[dict[str, Any]], list[list[str | None]]]:
    """Validate a reshape request and return the new columns and rows."""
    indices = _source_indices(params, len(columns))
    new_columns = _mapped_columns(columns, params)
    new_rows = [[cell_at(row, index) for index in indices] for row in rows]
    return new_columns, new_rows


__all__ = ["TableReshapeError", "build_table_reshape"]
