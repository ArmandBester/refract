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


def _two_group_columns(kind: str, columns: TableColumns, params: dict[str, Any]) -> list[int]:
    all_columns = list(range(len(columns)))
    if kind == "column":
        groups: list[tuple[int, ...]] = [(index,) for index in all_columns]
    elif kind == "grouped":
        grouped_columns = [
            _GroupedColumn(
                title=column_title(column, index),
                group=column.get("group") if isinstance(column.get("group"), str) else None,
            )
            for index, column in enumerate(columns)
        ]
        groups = [group.column_indices for group in resolve_grouped_columns(grouped_columns)]
    else:
        return all_columns
    group_a = params.get("group_a", 0)
    group_b = params.get("group_b", 1)
    if not (isinstance(group_a, int) and isinstance(group_b, int)):
        return all_columns
    if not (0 <= group_a < len(groups) and 0 <= group_b < len(groups)):
        return all_columns
    return sorted(set(groups[group_a]) | set(groups[group_b]))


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

    Most analyses read every column and row. The two-group comparison reads the
    rows of its selected groups only and keeps all column headers because its
    result echoes the column list. Logistic regression and PCA read only their
    selected columns, including headers.
    """
    if analysis_key == "two-group":
        indices = _two_group_columns(kind, columns, params)
        if len(indices) < len(columns):
            rows = [[row[index] if index < len(row) else None for index in indices] for row in rows]
    if analysis_key in {"logistic-regression", "poisson-regression"}:
        outcome = params.get("outcome_column")
        predictors = params.get("predictor_columns")
        if (
            isinstance(outcome, int)
            and isinstance(predictors, list)
            and all(isinstance(index, int) for index in predictors)
        ):
            indices = sorted({outcome, *predictors})
            if (
                indices
                and all(0 <= index < len(columns) for index in indices)
                and len(indices) < len(columns)
            ):
                rows = [
                    [row[index] if index < len(row) else None for index in indices] for row in rows
                ]
    if analysis_key == "pca":
        selected = params.get("column_indices")
        if (
            isinstance(selected, list)
            and len(selected) >= 2
            and len(set(selected)) == len(selected)
            and all(isinstance(index, int) for index in selected)
            and all(0 <= index < len(columns) for index in selected)
            and selected != list(range(len(columns)))
        ):
            indices = list(selected)
            columns = [columns[index] for index in indices]
            rows = [[row[index] if index < len(row) else None for index in indices] for row in rows]
    if analysis_key in {"n-way-anova", "n-way-anova-means", "n-way-anova-comparisons"}:
        response = params.get("response_column")
        factors = params.get("factor_columns")
        if (
            isinstance(response, int)
            and isinstance(factors, list)
            and 2 <= len(factors) <= 5
            and len(set(factors)) == len(factors)
            and all(isinstance(index, int) for index in factors)
            and response not in factors
        ):
            indices = sorted({response, *factors})
            if (
                indices
                and all(0 <= index < len(columns) for index in indices)
                and len(indices) < len(columns)
            ):
                columns = [columns[index] for index in indices]
                rows = [
                    [row[index] if index < len(row) else None for index in indices] for row in rows
                ]
    return full_table_fingerprint(kind, columns, rows)
