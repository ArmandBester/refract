"""Reshape table values between wide and long layouts into a new table snapshot."""

from __future__ import annotations

from typing import Any

from app.api.schemas import TableLongToWideRequest, TableWideToLongRequest
from app.stats.column_data import cell_at, column_title

MAX_RESULT_ROWS = 10_000
MAX_RESULT_COLUMNS = 500


class TableValueReshapeError(ValueError):
    """Raised when a value reshape request cannot be applied to a table."""


def _check_index(index: int, column_count: int, label: str) -> None:
    if index < 0 or index >= column_count:
        raise TableValueReshapeError(
            f"{label} column index {index} is outside the table ({column_count} columns)."
        )


def _unique_indices(indices: list[int], column_count: int, label: str) -> list[int]:
    for index in indices:
        _check_index(index, column_count, label)
    if len(set(indices)) != len(indices):
        raise TableValueReshapeError(f"{label} columns cannot repeat.")
    return list(indices)


def _column_heading(column: dict[str, Any], index: int) -> str:
    return column_title(column, index).strip() or f"Column {index + 1}"


def _required_title(text: str, label: str) -> str:
    title = text.strip()
    if not title:
        raise TableValueReshapeError(f"{label} title cannot be blank.")
    return title


def _check_limits(row_count: int, column_count: int) -> None:
    if column_count > MAX_RESULT_COLUMNS:
        raise TableValueReshapeError(
            f"The new table would have more than {MAX_RESULT_COLUMNS} columns."
        )
    if row_count > MAX_RESULT_ROWS:
        raise TableValueReshapeError(f"The new table would have more than {MAX_RESULT_ROWS} rows.")


def _trimmed_or_none(cell: str | None) -> str | None:
    if cell is None:
        return None
    text = cell.strip()
    return text or None


def build_wide_to_long(
    columns: list[dict[str, Any]],
    rows: list[list[str | None]],
    params: TableWideToLongRequest,
) -> tuple[list[dict[str, Any]], list[list[str | None]]]:
    """Stack selected value columns into one value column with a label column."""
    column_count = len(columns)
    keys = _unique_indices(params.key_column_indices, column_count, "Key")
    value_indices = [entry.source_column_index for entry in params.value_columns]
    _unique_indices(value_indices, column_count, "Value")
    if set(keys) & set(value_indices):
        raise TableValueReshapeError(
            "A source column cannot be both a key column and a value column."
        )
    covered = set(keys) | set(value_indices)
    for index in range(column_count):
        if index not in covered:
            raise TableValueReshapeError(
                f"Source column {index + 1} must be listed as a key column or a value column."
            )
    name_title = _required_title(params.name_column_title, "Name column")
    value_title = _required_title(params.value_column_title, "Value column")
    labels: list[str] = []
    for entry in params.value_columns:
        label = entry.label.strip()
        if not label:
            raise TableValueReshapeError("Value column label cannot be blank.")
        labels.append(label)
    if len(set(labels)) != len(labels):
        raise TableValueReshapeError("Value column labels cannot repeat.")
    new_columns = [
        {"title": _column_heading(columns[index], index), "role": "value", "group": None}
        for index in keys
    ]
    new_columns.append({"title": name_title, "role": "value", "group": None})
    new_columns.append({"title": value_title, "role": "value", "group": None})
    _check_limits(len(rows) * len(value_indices), len(new_columns))
    new_rows: list[list[str | None]] = []
    for row in rows:
        for entry, label in zip(params.value_columns, labels, strict=True):
            new_rows.append(
                [
                    *[cell_at(row, index) for index in keys],
                    label,
                    cell_at(row, entry.source_column_index),
                ]
            )
    return new_columns, new_rows


def build_long_to_wide(
    columns: list[dict[str, Any]],
    rows: list[list[str | None]],
    params: TableLongToWideRequest,
) -> tuple[list[dict[str, Any]], list[list[str | None]]]:
    """Turn name values into columns, one row per unique key."""
    column_count = len(columns)
    keys = _unique_indices(params.key_column_indices, column_count, "Key")
    name_index = params.name_column_index
    value_index = params.value_column_index
    _check_index(name_index, column_count, "Name")
    _check_index(value_index, column_count, "Value")
    if name_index == value_index:
        raise TableValueReshapeError("Name and value columns must differ.")
    if name_index in keys or value_index in keys:
        raise TableValueReshapeError(
            "A source column cannot be both a key column and a value column."
        )
    covered = set(keys) | {name_index, value_index}
    for index in range(column_count):
        if index not in covered:
            raise TableValueReshapeError(
                f"Source column {index + 1} must be a key column, the name column, "
                "or the value column."
            )
    names: list[str] = []
    key_order: list[tuple[str | None, ...]] = []
    key_cells: dict[tuple[str | None, ...], list[str | None]] = {}
    cells_by_key: dict[tuple[str | None, ...], dict[str, str | None]] = {}
    first_row_by_pair: dict[tuple[tuple[str | None, ...], str], int] = {}
    for row_index, row in enumerate(rows):
        name = _trimmed_or_none(cell_at(row, name_index))
        if name is None:
            raise TableValueReshapeError(f"Row {row_index + 1} name cell is blank.")
        key = tuple(_trimmed_or_none(cell_at(row, index)) for index in keys)
        pair = (key, name)
        if pair in first_row_by_pair:
            raise TableValueReshapeError(
                f"Rows {first_row_by_pair[pair] + 1} and {row_index + 1} have the same "
                f"key and name '{name}'."
            )
        first_row_by_pair[pair] = row_index
        if key not in cells_by_key:
            key_order.append(key)
            key_cells[key] = [cell_at(row, index) for index in keys]
            cells_by_key[key] = {}
            if len(key_order) > MAX_RESULT_ROWS:
                raise TableValueReshapeError(
                    f"The new table would have more than {MAX_RESULT_ROWS} rows."
                )
        if name not in names:
            names.append(name)
            if len(keys) + len(names) > MAX_RESULT_COLUMNS:
                raise TableValueReshapeError(
                    f"The new table would have more than {MAX_RESULT_COLUMNS} columns."
                )
        cells_by_key[key][name] = cell_at(row, value_index)
    new_columns = [
        {"title": _column_heading(columns[index], index), "role": "value", "group": None}
        for index in keys
    ]
    new_columns.extend({"title": name, "role": "value", "group": name} for name in names)
    new_rows = [
        [*key_cells[key], *[cells_by_key[key].get(name) for name in names]] for key in key_order
    ]
    return new_columns, new_rows


__all__ = ["TableValueReshapeError", "build_long_to_wide", "build_wide_to_long"]
