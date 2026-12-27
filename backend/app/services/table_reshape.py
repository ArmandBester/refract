"""Change a table's kind and column roles into a new table snapshot."""

from __future__ import annotations

from typing import Any

from app.api.schemas import TableReshapeRequest
from app.fitting.safe_expr import SafeExpressionError, compile_formula
from app.services.calculated_columns import CalculatedColumnError, normalize_formula
from app.stats.column_data import cell_at, column_title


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


def _validate_formulas(
    source_columns: list[dict[str, Any]],
    new_columns: list[dict[str, Any]],
    source_indices: list[int],
) -> None:
    if not any(column.get("formula") is not None for column in new_columns):
        return
    source_titles = [
        column_title(column, index).strip() for index, column in enumerate(source_columns)
    ]
    new_titles = [column_title(column, index).strip() for index, column in enumerate(new_columns)]
    source_to_new = {
        source_index: new_index for new_index, source_index in enumerate(source_indices)
    }
    for index, column in enumerate(new_columns):
        formula = column.get("formula")
        if formula is None:
            continue
        try:
            expression = normalize_formula(formula)
            source_refs, _source_evaluate = compile_formula(expression, source_titles)
        except (CalculatedColumnError, SafeExpressionError) as exc:
            raise TableReshapeError(
                f"Calculated column '{new_titles[index]}' has an invalid formula: {exc}"
            ) from exc
        try:
            new_refs, _new_evaluate = compile_formula(expression, new_titles)
        except SafeExpressionError as exc:
            raise TableReshapeError(
                f"Calculated column '{new_titles[index]}' formula must refer to the same "
                "columns after reshape; check renamed column titles."
            ) from exc
        mapped_refs = tuple(source_to_new[source_index] for source_index in source_refs)
        if mapped_refs != new_refs:
            raise TableReshapeError(
                f"Calculated column '{new_titles[index]}' formula must refer to the same "
                "columns after reshape; check renamed column titles."
            )


def build_table_reshape(
    columns: list[dict[str, Any]],
    rows: list[list[str | None]],
    params: TableReshapeRequest,
) -> tuple[list[dict[str, Any]], list[list[str | None]]]:
    """Validate a reshape request and return the new columns and rows."""
    indices = _source_indices(params, len(columns))
    new_columns = _mapped_columns(columns, params)
    if params.target_kind == "multiple_variables":
        _validate_formulas(columns, new_columns, indices)
    new_rows = [[cell_at(row, index) for index in indices] for row in rows]
    return new_columns, new_rows


__all__ = ["TableReshapeError", "build_table_reshape"]
