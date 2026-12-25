"""Pure computation for unweighted Deming regression with jackknife intervals."""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from app.stats.column_data import cell_at, classify_cell
from app.stats.common import ResidualDiagnostics, shapiro_wilk, sign_runs_test
from app.stats.deming_regression_models import (
    DemingRegressionInput,
    DemingRegressionInputError,
    DemingRegressionParams,
    DemingRegressionResult,
)
from app.stats.regression_checks import residual_assumption_checks

_MAX_COVARIANCE_TOLERANCE = 1e-15


def _deming_estimate(
    xs: np.ndarray,
    ys: np.ndarray,
    error_variance_ratio: float,
) -> tuple[tuple[float, float] | None, str | None]:
    """Return (slope, intercept) and a note when the fit is unavailable."""
    x_mean = float(xs.mean())
    y_mean = float(ys.mean())
    x_centered = xs - x_mean
    y_centered = ys - y_mean
    sxx = float(np.sum(x_centered * x_centered))
    syy = float(np.sum(y_centered * y_centered))
    sxy = float(np.sum(x_centered * y_centered))
    if sxx <= 0.0:
        return None, "X has zero variance; Deming regression is undefined."
    if syy <= 0.0:
        return None, "Y has zero variance; Deming regression is undefined."
    if abs(sxy) <= _MAX_COVARIANCE_TOLERANCE * math.sqrt(sxx * syy):
        return None, "The covariance of X and Y is zero; the Deming slope is undefined."
    try:
        delta = syy - error_variance_ratio * sxx
        root = math.sqrt(delta * delta + 4.0 * error_variance_ratio * sxy * sxy)
        slope = (delta + root) / (2.0 * sxy)
        intercept = y_mean - slope * x_mean
    except (OverflowError, ValueError):
        return None, "The Deming regression estimate is not finite."
    if not math.isfinite(slope) or not math.isfinite(intercept):
        return None, "The Deming regression estimate is not finite."
    return (slope, intercept), None


def _jackknife_se(values: list[float], n: int) -> float:
    mean_value = sum(values) / n
    squared = sum(((n - 1) * (mean_value - value)) ** 2 for value in values)
    return math.sqrt(squared / (n * (n - 1)))


def compute_deming_regression(
    data: DemingRegressionInput,
    params: DemingRegressionParams,
) -> DemingRegressionResult:
    if data.kind != "xy":
        raise DemingRegressionInputError("Deming regression is supported for XY tables.")
    if not data.columns:
        raise DemingRegressionInputError("The table has no columns.")
    if any(column.role not in {"x", "y"} for column in data.columns):
        raise DemingRegressionInputError("XY tables only allow x and y columns.")

    x_indices = [i for i, column in enumerate(data.columns) if column.role == "x"]
    y_indices = [i for i, column in enumerate(data.columns) if column.role == "y"]
    if len(x_indices) != 1:
        raise DemingRegressionInputError(
            f"Deming regression requires exactly one X column; this table has {len(x_indices)}."
        )
    if len(y_indices) != 1:
        raise DemingRegressionInputError(
            f"Deming regression requires exactly one Y column; this table has {len(y_indices)}."
        )

    x_index = x_indices[0]
    y_index = y_indices[0]
    x_title = data.columns[x_index].title
    y_title = data.columns[y_index].title
    pairs: list[tuple[float, float]] = []
    missing_pairs = 0
    non_numeric_pairs = 0
    for row in data.rows:
        x_kind, x_value = classify_cell(cell_at(row, x_index))
        y_kind, y_value = classify_cell(cell_at(row, y_index))
        if x_kind == "value" and y_kind == "value" and x_value is not None and y_value is not None:
            pairs.append((x_value, y_value))
        elif x_kind == "non_numeric" or y_kind == "non_numeric":
            non_numeric_pairs += 1
        else:
            missing_pairs += 1

    n = len(pairs)
    xs = np.asarray([pair[0] for pair in pairs], dtype=float)
    ys = np.asarray([pair[1] for pair in pairs], dtype=float)
    slope: float | None = None
    intercept: float | None = None
    slope_se: float | None = None
    intercept_se: float | None = None
    slope_lo: float | None = None
    slope_hi: float | None = None
    intercept_lo: float | None = None
    intercept_hi: float | None = None
    df: int | None = None
    note: str | None = None
    residuals: list[float] = []

    if n < 3:
        note = "At least three paired observations are required."
    else:
        estimate, fit_note = _deming_estimate(xs, ys, params.error_variance_ratio)
        if estimate is None:
            note = fit_note or "Deming regression is not available."
        else:
            slope, intercept = estimate
            df = n - 2
            jackknife: list[tuple[float, float]] = []
            jackknife_ok = True
            for omit in range(n):
                mask = np.arange(n) != omit
                omitted_estimate, _ = _deming_estimate(
                    xs[mask], ys[mask], params.error_variance_ratio
                )
                if omitted_estimate is None:
                    jackknife_ok = False
                    break
                jackknife.append(omitted_estimate)
            if jackknife_ok:
                jackknife_slopes = [entry[0] for entry in jackknife]
                jackknife_intercepts = [entry[1] for entry in jackknife]
                slope_se = _jackknife_se(jackknife_slopes, n)
                intercept_se = _jackknife_se(jackknife_intercepts, n)
                t_crit = float(stats.t.ppf((1.0 + params.confidence_level) / 2.0, df))
                slope_lo = slope - t_crit * slope_se
                slope_hi = slope + t_crit * slope_se
                intercept_lo = intercept - t_crit * intercept_se
                intercept_hi = intercept + t_crit * intercept_se
            else:
                note = (
                    "Jackknife standard errors are unavailable because a "
                    "leave-one-out fit is undefined."
                )
            residuals = [float(y - (intercept + slope * x)) for x, y in zip(xs, ys, strict=True)]

    shapiro_stat: float | None = None
    shapiro_p: float | None = None
    if len(residuals) >= 3:
        normality = shapiro_wilk(np.asarray(residuals, dtype=float))
        if normality.available:
            shapiro_stat = normality.statistic
            shapiro_p = normality.p_value
    runs_test = sign_runs_test(residuals)
    diagnostics = ResidualDiagnostics(
        shapiro_wilk_statistic=shapiro_stat,
        shapiro_wilk_p_value=shapiro_p,
        runs=runs_test.runs,
        expected_runs=runs_test.expected_runs,
        runs_z=runs_test.runs_z,
        runs_p_value=runs_test.p_value,
        residuals=residuals,
    )
    checks = residual_assumption_checks(
        y_title,
        diagnostics.shapiro_wilk_p_value,
        diagnostics.runs_p_value,
        params.alpha,
    )

    if slope is not None and intercept is not None:
        summary = (
            f"{y_title} vs {x_title}: Deming slope = {slope:.4g}, "
            f"intercept = {intercept:.4g} (n = {n}, error variance ratio = "
            f"{params.error_variance_ratio:g})."
        )
    else:
        summary = f"{y_title} vs {x_title}: not available (n = {n})."

    return DemingRegressionResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        x_column_index=x_index,
        x_column_title=x_title,
        y_column_index=y_index,
        y_column_title=y_title,
        n_pairs=n,
        missing_pairs=missing_pairs,
        non_numeric_pairs=non_numeric_pairs,
        available=slope is not None and intercept is not None,
        slope=slope,
        intercept=intercept,
        slope_standard_error=slope_se,
        intercept_standard_error=intercept_se,
        slope_ci_lower=slope_lo,
        slope_ci_upper=slope_hi,
        intercept_ci_lower=intercept_lo,
        intercept_ci_upper=intercept_hi,
        residual_degrees_of_freedom=df,
        note=note,
        diagnostics=diagnostics,
        checks=checks,
        summary=summary,
    )


__all__ = ["DemingRegressionInputError", "compute_deming_regression"]
