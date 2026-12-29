"""N-way ANOVA on Multiple variables tables.

The first factor order is the order of the selected factor columns. The model
contains all interactions and uses Type I sequential sums of squares, matching
base R ``aov(y ~ F1 * F2 * ...)``.
"""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from app.stats.column_data import cell_at, classify_cell, power_of_two_scale
from app.stats.common import bartlett_homogeneity, shapiro_wilk
from app.stats.n_way_anova_checks import build_checks
from app.stats.n_way_anova_design import (
    MAX_DESIGN_COLUMNS,
    build_design,
    design_column_count,
    sequential_sums_of_squares,
    term_factor_indices,
)
from app.stats.n_way_anova_models import (
    NWayAnovaCellSummary,
    NWayAnovaColumn,
    NWayAnovaEffect,
    NWayAnovaFactor,
    NWayAnovaInput,
    NWayAnovaInputError,
    NWayAnovaParams,
    NWayAnovaResult,
)
from app.stats.n_way_anova_summary import summarize_n_way_anova

__all__ = [
    "NWayAnovaCellSummary",
    "NWayAnovaColumn",
    "NWayAnovaEffect",
    "NWayAnovaFactor",
    "NWayAnovaInput",
    "NWayAnovaInputError",
    "NWayAnovaParams",
    "NWayAnovaResult",
    "compute_n_way_anova",
]


def _finite_or_none(value: float | None) -> float | None:
    if value is None:
        return None
    return value if math.isfinite(value) else None


def _validate_selection(data: NWayAnovaInput, params: NWayAnovaParams) -> tuple[int, list[int]]:
    if data.kind != "multiple_variables":
        raise NWayAnovaInputError("N-way ANOVA is supported for Multiple variables tables only.")
    if not data.columns:
        raise NWayAnovaInputError("The table has no columns.")
    column_count = len(data.columns)
    response_index = params.response_column
    if response_index < 0 or response_index >= column_count:
        raise NWayAnovaInputError(f"Response column index {response_index} is outside the table.")
    factor_indices = params.factor_columns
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


def compute_n_way_anova(data: NWayAnovaInput, params: NWayAnovaParams) -> NWayAnovaResult:
    response_index, factor_indices = _validate_selection(data, params)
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
    design_columns = design_column_count([len(levels) for levels in level_lists])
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
    max_absolute = max([abs(value) for value in numeric_values] + [0.0])
    scale = power_of_two_scale(max_absolute)
    scaled_values = [value / scale for value in numeric_values]
    factor_rows = [
        [level_maps[position][level] for position, level in enumerate(factor_values)]
        for _value, factor_values in used_rows
    ]

    scaled_cells: dict[tuple[int, ...], list[float]] = {}
    for scaled_value, factor_row in zip(scaled_values, factor_rows, strict=True):
        key = tuple(factor_row)
        scaled_cells.setdefault(key, []).append(scaled_value)

    y = np.asarray(scaled_values, dtype=float)
    factor_array = np.asarray(factor_rows, dtype=int)
    design, term_ends = build_design(factor_array, [len(levels) for levels in level_lists])
    sequential, sse_resid, rank_full, sse_total = sequential_sums_of_squares(y, design, term_ends)
    df_total = y.size - 1 if y.size >= 1 else 0
    df_resid = y.size - rank_full if y.size >= rank_full else 0
    ms_resid = sse_resid / df_resid if df_resid > 0 else None

    def f_and_p(ms_effect: float | None, df: int) -> tuple[float | None, float | None]:
        if ms_effect is None or ms_resid is None or ms_resid <= 0.0 or df <= 0 or df_resid <= 0:
            return None, None
        f_value = ms_effect / ms_resid
        p_value = float(stats.f.sf(f_value, df, df_resid))
        return _finite_or_none(f_value), _finite_or_none(p_value)

    def partial_eta(ss: float, df: int) -> float | None:
        if df <= 0 or df_resid <= 0:
            return None
        denominator = ss + sse_resid
        if denominator <= 0.0:
            return None
        return _finite_or_none(ss / denominator)

    effects: list[NWayAnovaEffect] = []
    for term, (ss_term, df_term) in zip(term_factor_indices(factor_count), sequential, strict=True):
        ms_term = ss_term / df_term if df_term > 0 else None
        f_value, p_value = f_and_p(ms_term, df_term)
        effects.append(
            NWayAnovaEffect(
                source=" x ".join(factor_titles[index] for index in term),
                factor_indices=list(term),
                ss=_finite_or_none(ss_term * scale * scale),
                df=float(df_term),
                ms=_finite_or_none(ms_term * scale * scale) if ms_term is not None else None,
                statistic=f_value,
                p_value=p_value,
                partial_eta_squared=partial_eta(ss_term, df_term),
            )
        )
    effects.append(
        NWayAnovaEffect(
            source="Residual",
            ss=_finite_or_none(sse_resid * scale * scale),
            df=float(df_resid),
            ms=_finite_or_none(ms_resid * scale * scale) if ms_resid is not None else None,
        )
    )
    effects.append(
        NWayAnovaEffect(
            source="Total",
            ss=_finite_or_none(sse_total * scale * scale),
            df=float(df_total),
        )
    )

    factors: list[NWayAnovaFactor] = []
    for factor_position, (levels, title, column_index) in enumerate(
        zip(level_lists, factor_titles, factor_indices, strict=True)
    ):
        means: list[float | None] = []
        for level_index in range(len(levels)):
            values = [
                scaled
                for scaled, factor_row in zip(scaled_values, factor_rows, strict=True)
                if factor_row[factor_position] == level_index
            ]
            means.append(_finite_or_none(float(np.mean(values)) * scale) if values else None)
        factors.append(
            NWayAnovaFactor(
                column_index=column_index,
                column=title,
                levels=levels,
                means=means,
            )
        )

    cell_summaries: list[NWayAnovaCellSummary] = []
    for key in sorted(scaled_cells):
        values = scaled_cells[key]
        sample_count = len(values)
        cell_summaries.append(
            NWayAnovaCellSummary(
                level_indices=list(key),
                levels=[level_lists[position][index] for position, index in enumerate(key)],
                n=sample_count,
                mean=(_finite_or_none(float(np.mean(values)) * scale) if sample_count else None),
                sd=(
                    _finite_or_none(float(np.std(values, ddof=1)) * scale)
                    if sample_count >= 2
                    else None
                ),
            )
        )

    try:
        coefficients, *_ = np.linalg.lstsq(design, y, rcond=None)
    except np.linalg.LinAlgError:
        coefficients = np.zeros(design.shape[1], dtype=float)
    if not np.all(np.isfinite(coefficients)):
        coefficients = np.zeros(design.shape[1], dtype=float)
    residuals = y - (design @ coefficients)
    if not np.all(np.isfinite(residuals)):
        residuals = np.zeros_like(y)
    residual_normality = shapiro_wilk(residuals)

    cell_arrays = [np.asarray(scaled_cells[key], dtype=float) for key in sorted(scaled_cells)]
    homogeneity = bartlett_homogeneity(cell_arrays)

    result = NWayAnovaResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        response_column=response_index,
        response_title=response_title,
        factors=factors,
        n_rows_used=len(used_rows),
        n_rows_excluded=excluded,
        cell_summaries=cell_summaries,
        effects=effects,
        residual_normality=residual_normality,
        homogeneity=homogeneity,
        checks=[],
        summary="",
    )
    result.checks = build_checks(result)
    result.summary = summarize_n_way_anova(result)
    return result
