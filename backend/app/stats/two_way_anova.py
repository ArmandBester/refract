"""Two-way ANOVA for Grouped tables.

Factor A comes from resolved group headers. Factor B comes from matching
subcolumn titles across those groups. Rows are replicate observations.
The first slice uses ordinary (between-subjects) two-way ANOVA with
Type I sequential sums of squares, matching base R ``aov(y ~ A * B)``.
"""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from app.stats.column_data import parse_numeric_column, power_of_two_scale
from app.stats.common import bartlett_homogeneity, shapiro_wilk
from app.stats.grouping import resolve_grouped_columns
from app.stats.two_way_anova_checks import build_checks
from app.stats.two_way_anova_models import (
    TwoWayAnovaCellSummary,
    TwoWayAnovaColumn,
    TwoWayAnovaEffect,
    TwoWayAnovaInput,
    TwoWayAnovaInputError,
    TwoWayAnovaParams,
    TwoWayAnovaResult,
)
from app.stats.two_way_anova_summary import summarize_two_way_anova

__all__ = [
    "TwoWayAnovaColumn",
    "TwoWayAnovaInput",
    "TwoWayAnovaInputError",
    "TwoWayAnovaParams",
    "TwoWayAnovaResult",
    "compute_two_way_anova",
]


def _finite_or_none(value: float | None) -> float | None:
    if value is None:
        return None
    return value if math.isfinite(value) else None


def _resolve_factors(
    data: TwoWayAnovaInput,
) -> tuple[
    list[str],
    list[str],
    list[list[list[float]]],
    list[list[int]],
    list[list[int]],
]:
    if data.kind != "grouped":
        raise TwoWayAnovaInputError("Two-way ANOVA is supported for Grouped tables only.")
    groups = resolve_grouped_columns(data.columns)
    if len(groups) < 2:
        raise TwoWayAnovaInputError("At least two Factor A levels are required.")
    factor_a = [group.title for group in groups]

    factor_b: list[str] = []
    for group in groups:
        for index in group.column_indices:
            title = data.columns[index].title
            if title not in factor_b:
                factor_b.append(title)
    if len(factor_b) < 2:
        raise TwoWayAnovaInputError("At least two Factor B levels are required.")

    for group in groups:
        titles = {data.columns[index].title for index in group.column_indices}
        if titles != set(factor_b):
            raise TwoWayAnovaInputError(
                "All Factor A groups must contain the same Factor B levels."
            )

    cell_values: list[list[list[float]]] = [[[] for _ in factor_b] for _ in factor_a]
    cell_missing: list[list[int]] = [[0 for _ in factor_b] for _ in factor_a]
    cell_non_numeric: list[list[int]] = [[0 for _ in factor_b] for _ in factor_a]

    for ai, group in enumerate(groups):
        for bi, level in enumerate(factor_b):
            columns = [
                index for index in group.column_indices if data.columns[index].title == level
            ]
            parsed_columns = [parse_numeric_column(data.rows, index) for index in columns]
            cell_values[ai][bi].extend(
                value for parsed in parsed_columns for value in parsed.values
            )
            cell_missing[ai][bi] += sum(parsed.missing for parsed in parsed_columns)
            cell_non_numeric[ai][bi] += sum(parsed.non_numeric for parsed in parsed_columns)

    return factor_a, factor_b, cell_values, cell_missing, cell_non_numeric


def _sse_for_design(y: np.ndarray, x: np.ndarray) -> tuple[float, int]:
    if x.size == 0:
        return float(np.dot(y, y)), 0
    if not (np.all(np.isfinite(x)) and np.all(np.isfinite(y))):
        return float("nan"), 0
    try:
        coef, *_ = np.linalg.lstsq(x, y, rcond=None)
    except np.linalg.LinAlgError:
        return float("nan"), 0
    if not np.all(np.isfinite(coef)):
        return float("nan"), 0
    residual = y - x @ coef
    if not np.all(np.isfinite(residual)):
        return float("nan"), 0
    rank = int(np.linalg.matrix_rank(x))
    return float(np.dot(residual, residual)), rank


def compute_two_way_anova(data: TwoWayAnovaInput, params: TwoWayAnovaParams) -> TwoWayAnovaResult:
    factor_a, factor_b, cell_values, cell_missing, cell_non_numeric = _resolve_factors(data)
    a_levels = len(factor_a)
    b_levels = len(factor_b)

    all_values = [value for row in cell_values for cell in row for value in cell]
    max_absolute = max([abs(value) for value in all_values] + [0.0])
    scale = power_of_two_scale(max_absolute)

    scaled_cells = [[[value / scale for value in cell] for cell in row] for row in cell_values]

    y_values: list[float] = []
    a_indices: list[int] = []
    b_indices: list[int] = []
    for ai in range(a_levels):
        for bi in range(b_levels):
            for value in scaled_cells[ai][bi]:
                y_values.append(value)
                a_indices.append(ai)
                b_indices.append(bi)

    y = np.asarray(y_values, dtype=float)
    a = np.asarray(a_indices, dtype=int)
    b = np.asarray(b_indices, dtype=int)

    # Design matrix: intercept, A dummies, B dummies, A:B dummies.
    columns: list[np.ndarray] = [np.ones(y.size, dtype=float)]
    for level in range(1, a_levels):
        columns.append((a == level).astype(float))
    for level in range(1, b_levels):
        columns.append((b == level).astype(float))
    for ai in range(1, a_levels):
        for bi in range(1, b_levels):
            columns.append(((a == ai) & (b == bi)).astype(float))

    x_full = np.column_stack(columns) if columns else np.zeros((y.size, 0))
    intercept_end = 1
    a_end = intercept_end + (a_levels - 1)
    b_end = a_end + (b_levels - 1)
    full_end = b_end + (a_levels - 1) * (b_levels - 1)

    x0 = x_full[:, :intercept_end]
    xa = x_full[:, :a_end]
    xab = x_full[:, :b_end]
    xf = x_full[:, :full_end]

    sse0, rank0 = _sse_for_design(y, x0)
    ssea, ranka = _sse_for_design(y, xa)
    sseb, rankb = _sse_for_design(y, xab)
    sser, rankr = _sse_for_design(y, xf)

    ss_total = sse0
    ss_a = sse0 - ssea
    ss_b = ssea - sseb
    ss_ab = sseb - sser
    ss_resid = sser

    df_total = y.size - 1 if y.size >= 1 else 0
    df_a = ranka - rank0
    df_b = rankb - ranka
    df_ab = rankr - rankb
    df_resid = y.size - rankr if y.size >= rankr else 0

    ms_a = ss_a / df_a if df_a > 0 else None
    ms_b = ss_b / df_b if df_b > 0 else None
    ms_ab = ss_ab / df_ab if df_ab > 0 else None
    ms_resid = ss_resid / df_resid if df_resid > 0 else None

    def _f_p(ss: float, df: int, ms_effect: float | None) -> tuple[float | None, float | None]:
        if ms_effect is None or ms_resid is None or ms_resid <= 0.0 or df <= 0 or df_resid <= 0:
            return None, None
        f_value = ms_effect / ms_resid
        p_value = float(stats.f.sf(f_value, df, df_resid))
        return _finite_or_none(f_value), _finite_or_none(p_value)

    f_a, p_a = _f_p(ss_a, df_a, ms_a)
    f_b, p_b = _f_p(ss_b, df_b, ms_b)
    f_ab, p_ab = _f_p(ss_ab, df_ab, ms_ab)

    def _partial_eta(ss: float, df: int) -> float | None:
        if df <= 0 or df_resid <= 0:
            return None
        denom = ss + ss_resid
        if denom <= 0.0:
            return None
        return _finite_or_none(ss / denom)

    effects = [
        TwoWayAnovaEffect(
            source="Factor A",
            ss=_finite_or_none(ss_a * scale * scale),
            df=float(df_a),
            ms=_finite_or_none(ms_a * scale * scale) if ms_a is not None else None,
            statistic=f_a,
            p_value=p_a,
            partial_eta_squared=_partial_eta(ss_a, df_a),
        ),
        TwoWayAnovaEffect(
            source="Factor B",
            ss=_finite_or_none(ss_b * scale * scale),
            df=float(df_b),
            ms=_finite_or_none(ms_b * scale * scale) if ms_b is not None else None,
            statistic=f_b,
            p_value=p_b,
            partial_eta_squared=_partial_eta(ss_b, df_b),
        ),
        TwoWayAnovaEffect(
            source="A x B interaction",
            ss=_finite_or_none(ss_ab * scale * scale),
            df=float(df_ab),
            ms=_finite_or_none(ms_ab * scale * scale) if ms_ab is not None else None,
            statistic=f_ab,
            p_value=p_ab,
            partial_eta_squared=_partial_eta(ss_ab, df_ab),
        ),
        TwoWayAnovaEffect(
            source="Residual",
            ss=_finite_or_none(ss_resid * scale * scale),
            df=float(df_resid),
            ms=_finite_or_none(ms_resid * scale * scale) if ms_resid is not None else None,
        ),
        TwoWayAnovaEffect(
            source="Total",
            ss=_finite_or_none(ss_total * scale * scale),
            df=float(df_total),
        ),
    ]

    cell_summaries: list[TwoWayAnovaCellSummary] = []
    factor_a_means: list[float | None] = []
    factor_b_means: list[float | None] = []

    for ai in range(a_levels):
        row_values = [value for bi in range(b_levels) for value in scaled_cells[ai][bi]]
        factor_a_means.append(
            _finite_or_none(float(np.mean(row_values)) * scale) if row_values else None
        )
    for bi in range(b_levels):
        col_values = [value for ai in range(a_levels) for value in scaled_cells[ai][bi]]
        factor_b_means.append(
            _finite_or_none(float(np.mean(col_values)) * scale) if col_values else None
        )

    for ai in range(a_levels):
        for bi in range(b_levels):
            values = scaled_cells[ai][bi]
            n = len(values)
            cell_summaries.append(
                TwoWayAnovaCellSummary(
                    factor_a_index=ai,
                    factor_a_level=factor_a[ai],
                    factor_b_index=bi,
                    factor_b_level=factor_b[bi],
                    n=n,
                    missing=cell_missing[ai][bi],
                    non_numeric=cell_non_numeric[ai][bi],
                    mean=_finite_or_none(float(np.mean(values)) * scale) if n else None,
                    sd=(_finite_or_none(float(np.std(values, ddof=1)) * scale) if n >= 2 else None),
                    notes=(
                        [
                            (
                                f"{cell_non_numeric[ai][bi]} non-numeric or "
                                "non-finite cell(s) were ignored."
                            )
                        ]
                        if cell_non_numeric[ai][bi]
                        else []
                    ),
                )
            )

    try:
        residual_coefficients, *_ = np.linalg.lstsq(xf, y, rcond=None)
    except np.linalg.LinAlgError:
        residual_coefficients = np.zeros(xf.shape[1], dtype=float)
    if not np.all(np.isfinite(residual_coefficients)):
        residual_coefficients = np.zeros(xf.shape[1], dtype=float)
    residuals = y - (xf @ residual_coefficients)
    if not np.all(np.isfinite(residuals)):
        residuals = np.zeros_like(y)
    residual_normality = shapiro_wilk(residuals)

    cell_arrays = [
        np.asarray(scaled_cells[ai][bi], dtype=float)
        for ai in range(a_levels)
        for bi in range(b_levels)
        if scaled_cells[ai][bi]
    ]
    homogeneity = bartlett_homogeneity(cell_arrays)

    result = TwoWayAnovaResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        factor_a_levels=factor_a,
        factor_b_levels=factor_b,
        cell_summaries=cell_summaries,
        factor_a_means=factor_a_means,
        factor_b_means=factor_b_means,
        effects=effects,
        residual_normality=residual_normality,
        homogeneity=homogeneity,
        checks=[],
        summary="",
    )
    result.checks = build_checks(result)
    result.summary = summarize_two_way_anova(result)
    return result
