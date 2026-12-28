"""Pure computation for comparing slopes and intercepts of two lines."""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from app.stats.column_data import cell_at, classify_cell
from app.stats.common import ResidualDiagnostics, shapiro_wilk, sign_runs_test
from app.stats.compare_slopes_intercepts_models import (
    CompareSlopesInterceptsInput,
    CompareSlopesInterceptsInputError,
    CompareSlopesInterceptsLine,
    CompareSlopesInterceptsParallelFit,
    CompareSlopesInterceptsParallelLine,
    CompareSlopesInterceptsParams,
    CompareSlopesInterceptsResult,
    RegressionComparisonTest,
)
from app.stats.regression_checks import residual_assumption_checks
from app.stats.simple_linear_regression_fit import LinearFit, fit_linear

_EQUAL_SLOPES_NOTE = "This test assumes equal slopes."
_RSS_RELATIVE_TOLERANCE = 1e-12


def _extract_pairs(
    rows: list[list[str | None]], x_index: int, y_index: int
) -> tuple[list[tuple[float, float]], int, int]:
    pairs: list[tuple[float, float]] = []
    missing = 0
    non_numeric = 0
    for row in rows:
        x_kind, x_value = classify_cell(cell_at(row, x_index))
        y_kind, y_value = classify_cell(cell_at(row, y_index))
        if x_kind == "value" and y_kind == "value" and x_value is not None and y_value is not None:
            pairs.append((x_value, y_value))
        elif x_kind == "non_numeric" or y_kind == "non_numeric":
            non_numeric += 1
        else:
            missing += 1
    return pairs, missing, non_numeric


def _line_diagnostics(fit: LinearFit | None) -> ResidualDiagnostics:
    residuals = fit.residuals if fit is not None else []
    shapiro_stat: float | None = None
    shapiro_p: float | None = None
    if len(residuals) >= 3:
        normality = shapiro_wilk(np.asarray(residuals, dtype=float))
        if normality.available:
            shapiro_stat = normality.statistic
            shapiro_p = normality.p_value
    runs_test = sign_runs_test(residuals)
    return ResidualDiagnostics(
        shapiro_wilk_statistic=shapiro_stat,
        shapiro_wilk_p_value=shapiro_p,
        runs=runs_test.runs,
        expected_runs=runs_test.expected_runs,
        runs_z=runs_test.runs_z,
        runs_p_value=runs_test.p_value,
        residuals=residuals,
    )


def _ols_rss(design: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, float] | None:
    if not (np.all(np.isfinite(design)) and np.all(np.isfinite(y))):
        return None
    try:
        coefficients, _, _, _ = np.linalg.lstsq(design, y, rcond=None)
    except np.linalg.LinAlgError:
        return None
    if not np.all(np.isfinite(coefficients)):
        return None
    residuals = y - design @ coefficients
    if not np.all(np.isfinite(residuals)):
        return None
    return coefficients, float(np.sum(residuals * residuals))


def _is_zero_rss(rss: float, total_ss: float) -> bool:
    return rss <= _RSS_RELATIVE_TOLERANCE * max(1.0, total_ss)


def _comparison_test(
    *,
    full_rss: float,
    reduced_rss: float,
    total_ss: float,
    df2: int,
    full_perfect_note: str,
    degenerate_note: str,
) -> RegressionComparisonTest:
    if _is_zero_rss(full_rss, total_ss):
        return RegressionComparisonTest(
            available=False,
            full_residual_sum_of_squares=full_rss,
            reduced_residual_sum_of_squares=reduced_rss,
            note=full_perfect_note,
        )
    numerator = max(0.0, reduced_rss - full_rss)
    f_statistic = numerator / (full_rss / df2)
    if not math.isfinite(f_statistic):
        return RegressionComparisonTest(
            available=False,
            full_residual_sum_of_squares=full_rss,
            reduced_residual_sum_of_squares=reduced_rss,
            note=degenerate_note,
        )
    p_value = float(stats.f.sf(f_statistic, 1, df2))
    return RegressionComparisonTest(
        available=True,
        f_statistic=f_statistic,
        df2=df2,
        p_value=p_value,
        full_residual_sum_of_squares=full_rss,
        reduced_residual_sum_of_squares=reduced_rss,
    )


def compute_compare_slopes_intercepts(
    data: CompareSlopesInterceptsInput,
    params: CompareSlopesInterceptsParams,
) -> CompareSlopesInterceptsResult:
    if data.kind != "xy":
        raise CompareSlopesInterceptsInputError(
            "Comparing slopes and intercepts is supported for XY tables."
        )
    if not data.columns:
        raise CompareSlopesInterceptsInputError("The table has no columns.")
    if any(column.role not in {"x", "y"} for column in data.columns):
        raise CompareSlopesInterceptsInputError("XY tables only allow x and y columns.")

    x_indices = [i for i, column in enumerate(data.columns) if column.role == "x"]
    y_indices = [i for i, column in enumerate(data.columns) if column.role == "y"]
    if len(x_indices) != 1:
        raise CompareSlopesInterceptsInputError(
            "Comparing slopes and intercepts requires exactly one X column; "
            f"this table has {len(x_indices)}."
        )
    if len(y_indices) != 2:
        raise CompareSlopesInterceptsInputError(
            "Comparing slopes and intercepts requires exactly two Y columns; "
            f"this table has {len(y_indices)}."
        )

    x_index = x_indices[0]
    x_title = data.columns[x_index].title
    line_models: list[CompareSlopesInterceptsLine] = []
    fitted_lines: list[LinearFit] = []
    group_xs: list[np.ndarray] = []
    group_ys: list[np.ndarray] = []
    checks = []

    for y_index in y_indices:
        y_title = data.columns[y_index].title
        pairs, missing, non_numeric = _extract_pairs(data.rows, x_index, y_index)
        n = len(pairs)
        xs = np.asarray([pair[0] for pair in pairs], dtype=float)
        ys = np.asarray([pair[1] for pair in pairs], dtype=float)
        fit: LinearFit | None = None
        note: str | None = None
        if n < 3:
            note = "At least three paired observations are required."
        elif xs.min() >= xs.max():
            note = "X has zero variance; the line fit is undefined."
        else:
            fit = fit_linear(xs, ys)
        diagnostics = _line_diagnostics(fit)
        line_models.append(
            CompareSlopesInterceptsLine(
                column_index=y_index,
                title=y_title,
                n_pairs=n,
                missing_pairs=missing,
                non_numeric_pairs=non_numeric,
                available=fit is not None,
                slope=fit.slope if fit is not None else None,
                intercept=fit.intercept if fit is not None else None,
                residual_degrees_of_freedom=fit.df if fit is not None else None,
                note=note,
                diagnostics=diagnostics,
            )
        )
        if fit is not None:
            fitted_lines.append(fit)
        group_xs.append(xs)
        group_ys.append(ys)
        checks.extend(
            residual_assumption_checks(
                y_title,
                diagnostics.shapiro_wilk_p_value,
                diagnostics.runs_p_value,
                params.alpha,
            )
        )

    if len(fitted_lines) != 2:
        unavailable_note = "Both lines must be available for the comparison."
        parallel_fit = CompareSlopesInterceptsParallelFit(available=False, note=unavailable_note)
        slope_test = RegressionComparisonTest(available=False, note=unavailable_note)
        intercept_test = RegressionComparisonTest(
            available=False, note=f"{_EQUAL_SLOPES_NOTE} {unavailable_note}"
        )
        summary = (
            f"{line_models[0].title} and {line_models[1].title} vs {x_title}: "
            "comparison is not available because both lines must be fitted."
        )
    else:
        x_all = np.concatenate(group_xs)
        y_all = np.concatenate(group_ys)
        n_total = len(y_all)
        total_ss = float(np.sum((y_all - y_all.mean()) ** 2))
        separate_rss = sum(fit.rss for fit in fitted_lines)

        group1 = np.arange(n_total) < len(group_xs[0])
        group2 = ~group1
        parallel_design = np.column_stack([group1.astype(float), group2.astype(float), x_all])
        parallel_result = _ols_rss(parallel_design, y_all)
        common_result = _ols_rss(
            np.column_stack([np.ones(n_total, dtype=float), x_all]), y_all
        )
        if parallel_result is None or common_result is None:
            unavailable_note = "The comparison is not computable for these data."
            parallel_fit = CompareSlopesInterceptsParallelFit(
                available=False, note=unavailable_note
            )
            slope_test = RegressionComparisonTest(available=False, note=unavailable_note)
            intercept_test = RegressionComparisonTest(
                available=False, note=f"{_EQUAL_SLOPES_NOTE} {unavailable_note}"
            )
            summary = (
                f"{line_models[0].title} and {line_models[1].title} vs {x_title}: "
                "comparison is not available; see notes."
            )
            return CompareSlopesInterceptsResult(
                table_id=data.table_id,
                table_name=data.table_name,
                kind=data.kind,
                params=params,
                x_column_index=x_index,
                x_column_title=x_title,
                lines=line_models,
                parallel_fit=parallel_fit,
                slope_test=slope_test,
                intercept_test=intercept_test,
                checks=checks,
                summary=summary,
            )
        parallel_coefficients, parallel_rss = parallel_result
        _, common_rss = common_result

        parallel_fit = CompareSlopesInterceptsParallelFit(
            available=True,
            common_slope=float(parallel_coefficients[2]),
            intercepts=[
                CompareSlopesInterceptsParallelLine(
                    title=line_models[0].title,
                    intercept=float(parallel_coefficients[0]),
                ),
                CompareSlopesInterceptsParallelLine(
                    title=line_models[1].title,
                    intercept=float(parallel_coefficients[1]),
                ),
            ],
        )
        slope_test = _comparison_test(
            full_rss=separate_rss,
            reduced_rss=parallel_rss,
            total_ss=total_ss,
            df2=n_total - 4,
            full_perfect_note="Separate lines fit perfectly; the slope F test is undefined.",
            degenerate_note="The slope F test is not available for these data.",
        )
        intercept_test = _comparison_test(
            full_rss=parallel_rss,
            reduced_rss=common_rss,
            total_ss=total_ss,
            df2=n_total - 3,
            full_perfect_note=(
                "The parallel lines fit perfectly; the intercept F test is undefined."
            ),
            degenerate_note="The intercept F test is not available for these data.",
        )
        if intercept_test.available:
            intercept_test.note = _EQUAL_SLOPES_NOTE
        else:
            intercept_test.note = f"{_EQUAL_SLOPES_NOTE} {intercept_test.note}"

        if slope_test.available and intercept_test.available:
            summary = (
                f"{line_models[0].title} and {line_models[1].title} vs {x_title}: "
                f"slope comparison F(1, {slope_test.df2}) = "
                f"{slope_test.f_statistic:.4g}, p = {slope_test.p_value:.4g}; "
                f"intercept comparison F(1, {intercept_test.df2}) = "
                f"{intercept_test.f_statistic:.4g}, p = {intercept_test.p_value:.4g} "
                "(assumes equal slopes)."
            )
        else:
            summary = (
                f"{line_models[0].title} and {line_models[1].title} vs {x_title}: "
                "slope comparison and intercept comparison are not available; see notes."
            )

    return CompareSlopesInterceptsResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        x_column_index=x_index,
        x_column_title=x_title,
        lines=line_models,
        parallel_fit=parallel_fit,
        slope_test=slope_test,
        intercept_test=intercept_test,
        checks=checks,
        summary=summary,
    )


__all__ = [
    "CompareSlopesInterceptsInputError",
    "compute_compare_slopes_intercepts",
]
