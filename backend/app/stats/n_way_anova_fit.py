"""Shared data preparation and model fitting for N-way ANOVA analyses."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from app.stats.column_data import cell_at, classify_cell, power_of_two_scale
from app.stats.n_way_anova_design import (
    MAX_DESIGN_COLUMNS,
    build_design,
    sequential_sums_of_squares,
)
from app.stats.n_way_anova_models import NWayAnovaInput, NWayAnovaInputError


@dataclass(frozen=True)
class NWayAnovaPrepared:
    response_index: int
    response_title: str
    factor_indices: list[int]
    factor_titles: list[str]
    level_lists: list[list[str]]
    n_rows_used: int
    n_rows_excluded: int
    scale: float
    scaled_values: list[float]
    factor_rows: list[list[int]]
    cells: dict[tuple[int, ...], list[float]]


@dataclass(frozen=True)
class NWayAnovaModelFit:
    prepared: NWayAnovaPrepared
    design: np.ndarray
    term_ends: list[int]
    sequential: list[tuple[float, int]]
    sse_resid: float
    rank_full: int
    sse_total: float
    df_total: int
    df_resid: int
    ms_resid: float | None
    coefficients: np.ndarray
    residuals: np.ndarray


def _validate_selection(
    data: NWayAnovaInput, response_column: int, factor_columns: list[int]
) -> tuple[int, list[int]]:
    if data.kind != "multiple_variables":
        raise NWayAnovaInputError("N-way ANOVA is supported for Multiple variables tables only.")
    if not data.columns:
        raise NWayAnovaInputError("The table has no columns.")
    column_count = len(data.columns)
    response_index = response_column
    if response_index < 0 or response_index >= column_count:
        raise NWayAnovaInputError(f"Response column index {response_index} is outside the table.")
    factor_indices = factor_columns
    if len(factor_indices) < 2 or len(factor_indices) > 5:
        raise NWayAnovaInputError("Choose between 2 and 5 factor columns.")
    if len(set(factor_indices)) != len(factor_indices):
        raise NWayAnovaInputError("Factor columns cannot repeat.")
    for index in factor_indices:
        if index < 0 or index >= column_count:
            raise NWayAnovaInputError(f"Factor column index {index} is outside the table.")
        if index == response_index:
            raise NWayAnovaInputError("The response column cannot also be a factor.")
    return response_index, factor_indices


def _factor_text(row: list[str | None], index: int) -> str | None:
    raw = cell_at(row, index)
    if raw is None:
        return None
    text = raw.strip()
    return text if text else None


def prepare_n_way_anova(
    data: NWayAnovaInput, response_column: int, factor_columns: list[int]
) -> NWayAnovaPrepared:
    """Validate the table selection, parse kept rows, and build level metadata."""
    response_index, factor_indices = _validate_selection(data, response_column, factor_columns)
    response_title = data.columns[response_index].title
    factor_titles = [data.columns[index].title for index in factor_indices]

    used_rows: list[tuple[float, list[str]]] = []
    excluded = 0
    for row in data.rows:
        kind, value = classify_cell(cell_at(row, response_index))
        if kind != "value" or value is None:
            excluded += 1
            continue
        factor_values: list[str] = []
        complete = True
        for index in factor_indices:
            text = _factor_text(row, index)
            if text is None:
                complete = False
                break
            factor_values.append(text)
        if not complete:
            excluded += 1
            continue
        used_rows.append((value, factor_values))
    if not used_rows:
        raise NWayAnovaInputError("No rows have a numeric response and complete factor values.")

    factor_count = len(factor_indices)
    level_lists: list[list[str]] = [[] for _ in range(factor_count)]
    for _value, factor_values in used_rows:
        for factor_position, level in enumerate(factor_values):
            if level not in level_lists[factor_position]:
                level_lists[factor_position].append(level)
    for title, levels in zip(factor_titles, level_lists, strict=True):
        if len(levels) < 2:
            raise NWayAnovaInputError(f"Factor '{title}' must have at least two levels.")
    design_columns = math.prod(len(levels) for levels in level_lists)
    if design_columns > MAX_DESIGN_COLUMNS:
        raise NWayAnovaInputError(
            f"The selected factors create {design_columns} design columns, over the limit "
            f"of {MAX_DESIGN_COLUMNS}. Select fewer factors or reduce the number of "
            "factor levels."
        )

    level_maps = [
        {level: position for position, level in enumerate(levels)} for levels in level_lists
    ]
    numeric_values = [value for value, _factor_values in used_rows]
    max_absolute = max(abs(value) for value in numeric_values)
    scale = power_of_two_scale(max_absolute)
    scaled_values = [value / scale for value in numeric_values]
    factor_rows = [
        [level_maps[position][level] for position, level in enumerate(factor_values)]
        for _value, factor_values in used_rows
    ]
    cells: dict[tuple[int, ...], list[float]] = {}
    for scaled_value, factor_row in zip(scaled_values, factor_rows, strict=True):
        cells.setdefault(tuple(factor_row), []).append(scaled_value)

    return NWayAnovaPrepared(
        response_index=response_index,
        response_title=response_title,
        factor_indices=list(factor_indices),
        factor_titles=factor_titles,
        level_lists=level_lists,
        n_rows_used=len(used_rows),
        n_rows_excluded=excluded,
        scale=scale,
        scaled_values=scaled_values,
        factor_rows=factor_rows,
        cells=cells,
    )


def fit_n_way_anova(prepared: NWayAnovaPrepared) -> NWayAnovaModelFit:
    """Fit the full factorial model and compute Type I sequential sums of squares."""
    y = np.asarray(prepared.scaled_values, dtype=float)
    factor_array = np.asarray(prepared.factor_rows, dtype=int)
    design, term_ends = build_design(factor_array, [len(levels) for levels in prepared.level_lists])
    sequential, sse_resid, rank_full, sse_total = sequential_sums_of_squares(y, design, term_ends)
    df_total = y.size - 1
    df_resid = y.size - rank_full if y.size >= rank_full else 0
    ms_resid = sse_resid / df_resid if df_resid > 0 else None
    try:
        coefficients, *_ = np.linalg.lstsq(design, y, rcond=None)
    except np.linalg.LinAlgError:
        coefficients = np.zeros(design.shape[1], dtype=float)
    if not np.all(np.isfinite(coefficients)):
        coefficients = np.zeros(design.shape[1], dtype=float)
    residuals = y - (design @ coefficients)
    if not np.all(np.isfinite(residuals)):
        residuals = np.zeros_like(y)
    return NWayAnovaModelFit(
        prepared=prepared,
        design=design,
        term_ends=term_ends,
        sequential=sequential,
        sse_resid=sse_resid,
        rank_full=rank_full,
        sse_total=sse_total,
        df_total=df_total,
        df_resid=df_resid,
        ms_resid=ms_resid,
        coefficients=coefficients,
        residuals=residuals,
    )


__all__ = [
    "NWayAnovaModelFit",
    "NWayAnovaPrepared",
    "fit_n_way_anova",
    "prepare_n_way_anova",
]
