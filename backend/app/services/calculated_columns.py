"""Calculated columns for Multiple variables tables."""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from app.fitting.safe_expr import (
    FormulaEvaluator,
    SafeExpressionError,
    compile_formula,
)
from app.stats.column_data import cell_at, classify_cell, column_title


class CalculatedColumnError(ValueError):
    """Raised when a column formula or dependency graph is invalid."""


def normalize_formula(formula: str) -> str:
    """Trim a formula and remove one optional leading equals sign."""
    text = formula.strip()
    if text.startswith("="):
        text = text[1:].strip()
    if not text:
        raise CalculatedColumnError("Formula cannot be empty.")
    return text


def _format_number(value: float) -> str | None:
    if not math.isfinite(value):
        return None
    if value == 0.0:
        return "0"
    text = f"{value:.12g}"
    if text == "-0":
        return "0"
    return text


def _topological_order(
    formula_indices: list[int],
    compiled: dict[int, tuple[tuple[int, ...], FormulaEvaluator]],
    titles: list[str],
) -> list[int]:
    formula_set = set(formula_indices)
    state: dict[int, int] = {}
    order: list[int] = []

    def visit(index: int, stack: list[int]) -> None:
        current = state.get(index, 0)
        if current == 1:
            start = stack.index(index)
            cycle = [titles[item] for item in stack[start:]] + [titles[index]]
            raise CalculatedColumnError(
                "Calculated columns form a cycle: " + " -> ".join(cycle) + "."
            )
        if current == 2:
            return
        state[index] = 1
        stack.append(index)
        references, _evaluate = compiled[index]
        for reference in references:
            if reference in formula_set:
                visit(reference, stack)
        stack.pop()
        state[index] = 2
        order.append(index)

    for index in formula_indices:
        visit(index, [])
    return order


def apply_calculated_columns(
    kind: str,
    columns: list[dict[str, Any]],
    rows: list[list[str | None]],
) -> list[list[str | None]]:
    """Validate formulas and return rows with calculated columns recomputed."""
    has_formulas = any(column.get("formula") is not None for column in columns)
    if not has_formulas:
        return rows
    if kind != "multiple_variables":
        raise CalculatedColumnError(
            "Calculated columns are only supported for Multiple variables tables."
        )

    titles = [column_title(column, index).strip() for index, column in enumerate(columns)]
    compiled: dict[int, tuple[tuple[int, ...], FormulaEvaluator]] = {}
    formula_indices: list[int] = []
    for index, column in enumerate(columns):
        raw = column.get("formula")
        if raw is None:
            continue
        if not isinstance(raw, str):
            raise CalculatedColumnError(f"Formula on column '{titles[index]}' must be text.")
        try:
            expression = normalize_formula(raw)
            compiled[index] = compile_formula(expression, titles)
        except (CalculatedColumnError, SafeExpressionError) as exc:
            raise CalculatedColumnError(f"Formula on column '{titles[index]}': {exc}") from exc
        formula_indices.append(index)

    order = _topological_order(formula_indices, compiled, titles)
    width = len(columns)
    result_rows = [(list(row) + [None] * width)[:width] for row in rows]
    arrays: dict[int, np.ndarray] = {}

    def column_array(index: int) -> np.ndarray:
        cached = arrays.get(index)
        if cached is not None:
            return cached
        values: list[float] = []
        for row in result_rows:
            cell_kind, cell_value = classify_cell(cell_at(row, index))
            values.append(
                cell_value if cell_kind == "value" and cell_value is not None else math.nan
            )
        array = np.asarray(values, dtype=float)
        arrays[index] = array
        return array

    for index in order:
        references, evaluate = compiled[index]
        matrix = np.full((len(result_rows), width), math.nan, dtype=float)
        for reference in references:
            matrix[:, reference] = column_array(reference)
        outputs = evaluate(matrix)
        arrays[index] = outputs
        for row_index, output in enumerate(outputs):
            result_rows[row_index][index] = _format_number(float(output))
    return result_rows


__all__ = [
    "CalculatedColumnError",
    "apply_calculated_columns",
    "normalize_formula",
]
