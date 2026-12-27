"""Select columns and rows into a new table snapshot."""

from __future__ import annotations

import math
from typing import Any

from app.api.schemas import TableRowSelection, TableSubsetCondition, TableSubsetRequest
from app.fitting.safe_expr import SafeExpressionError, compile_formula
from app.services.calculated_columns import CalculatedColumnError, normalize_formula
from app.stats.column_data import cell_at, column_title

ORDERING_OPERATORS = {
    "less_than",
    "less_than_or_equal",
    "greater_than",
    "greater_than_or_equal",
}


class TableSubsetError(ValueError):
    """Raised when a subset request cannot be applied to a table."""


def _parse_finite(text: str) -> float | None:
    try:
        value = float(text)
    except ValueError:
        return None
    if not math.isfinite(value):
        return None
    return value


def _cell_text(row: list[str | None], index: int) -> str:
    value = cell_at(row, index)
    return "" if value is None else value.strip()


def _row_indices(selection: TableRowSelection, row_count: int) -> list[int]:
    if selection.mode == "all":
        if (
            selection.row_start is not None
            or selection.row_end is not None
            or selection.row_indices is not None
        ):
            raise TableSubsetError("Row range and row indices are not allowed for all rows.")
        return list(range(row_count))
    if selection.mode == "range":
        if selection.row_indices is not None:
            raise TableSubsetError("Row indices are not allowed for a row range.")
        if selection.row_start is None or selection.row_end is None:
            raise TableSubsetError("A row range needs row_start and row_end.")
        start = selection.row_start
        end = selection.row_end
        if start > end:
            raise TableSubsetError("row_start must not exceed row_end.")
        if end > row_count:
            raise TableSubsetError(f"Row range end {end} is outside the table ({row_count} rows).")
        return list(range(start, end))
    if selection.row_start is not None or selection.row_end is not None:
        raise TableSubsetError("Row range is not allowed for row indices selection.")
    if selection.row_indices is None:
        raise TableSubsetError("Row indices are required for row indices selection.")
    if len(set(selection.row_indices)) != len(selection.row_indices):
        raise TableSubsetError("Row indices cannot repeat.")
    for index in selection.row_indices:
        if index < 0 or index >= row_count:
            raise TableSubsetError(f"Row index {index} is outside the table ({row_count} rows).")
    return list(selection.row_indices)


def _validate_conditions(conditions: list[TableSubsetCondition], column_count: int) -> None:
    for condition in conditions:
        if condition.column_index < 0 or condition.column_index >= column_count:
            raise TableSubsetError(
                f"Condition column index {condition.column_index} is outside the table "
                f"({column_count} columns)."
            )
        target = condition.value.strip()
        if not target:
            raise TableSubsetError("Condition value cannot be blank.")
        if condition.operator in ORDERING_OPERATORS and _parse_finite(target) is None:
            raise TableSubsetError(
                f"Condition value {target!r} must be a finite number for "
                f"operator {condition.operator!r}."
            )


def _condition_matches(cell: str | None, condition: TableSubsetCondition) -> bool:
    text = "" if cell is None else cell.strip()
    if text == "":
        return False
    target = condition.value.strip()
    operator = condition.operator
    if operator == "contains":
        return target in text
    if operator in {"equals", "not_equals"}:
        cell_number = _parse_finite(text)
        target_number = _parse_finite(target)
        if cell_number is not None and target_number is not None:
            matched = cell_number == target_number
        else:
            matched = text == target
        return matched if operator == "equals" else not matched
    cell_number = _parse_finite(text)
    target_number = _parse_finite(target)
    assert target_number is not None
    if cell_number is None:
        return False
    if operator == "less_than":
        return cell_number < target_number
    if operator == "less_than_or_equal":
        return cell_number <= target_number
    if operator == "greater_than":
        return cell_number > target_number
    return cell_number >= target_number


def _select_columns(
    columns: list[dict[str, Any]],
    selected_indices: list[int],
) -> list[dict[str, Any]]:
    column_count = len(columns)
    if len(set(selected_indices)) != len(selected_indices):
        raise TableSubsetError("Selected columns cannot repeat.")
    for index in selected_indices:
        if index < 0 or index >= column_count:
            raise TableSubsetError(
                f"Column index {index} is outside the table ({column_count} columns)."
            )
    titles = [column_title(column, index).strip() for index, column in enumerate(columns)]
    selected_set = set(selected_indices)
    new_columns: list[dict[str, Any]] = []
    for index in selected_indices:
        column = columns[index]
        formula = column.get("formula")
        if formula is not None:
            try:
                expression = normalize_formula(formula) if isinstance(formula, str) else ""
                references, _evaluate = compile_formula(expression, titles)
            except (CalculatedColumnError, SafeExpressionError) as exc:
                raise TableSubsetError(
                    f"Calculated column '{titles[index]}' has an invalid formula: {exc}"
                ) from exc
            for reference in references:
                if reference not in selected_set:
                    raise TableSubsetError(
                        f"Calculated column '{titles[index]}' refers to column "
                        f"'{titles[reference]}' which is not selected."
                    )
        new_columns.append(dict(column))
    return new_columns


def build_table_subset(
    columns: list[dict[str, Any]],
    rows: list[list[str | None]],
    params: TableSubsetRequest,
) -> tuple[list[dict[str, Any]], list[list[str | None]]]:
    """Validate a subset request and return selected columns and rows."""
    _validate_conditions(params.conditions, len(columns))
    new_columns = _select_columns(columns, params.column_indices)
    row_indices = _row_indices(params.row_selection, len(rows))
    filtered = [
        index
        for index in row_indices
        if all(
            _condition_matches(cell_at(rows[index], condition.column_index), condition)
            for condition in params.conditions
        )
    ]
    new_rows = [
        [cell_at(rows[row_index], column_index) for column_index in params.column_indices]
        for row_index in filtered
    ]
    return new_columns, new_rows


__all__ = ["TableSubsetError", "build_table_subset"]
