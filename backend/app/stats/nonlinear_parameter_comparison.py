"""Pure computation for comparing one nonlinear parameter between two datasets."""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from app.stats.column_data import cell_at, classify_cell
from app.stats.common import (
    AssumptionCheck,
    ResidualDiagnostics,
    shapiro_wilk,
    sign_runs_test,
)
from app.stats.nonlinear_parameter_comparison_models import (
    NonlinearParameterComparisonDataset,
    NonlinearParameterComparisonInput,
    NonlinearParameterComparisonInputError,
    NonlinearParameterComparisonParams,
    NonlinearParameterComparisonResult,
    NonlinearParameterComparisonTest,
)
from app.stats.nonlinear_regression_fit import NonlinearFit, fit_nonlinear
from app.stats.nonlinear_regression_models import (
    NonlinearBandPoint,
    NonlinearCurvePoint,
    NonlinearFitResult,
    NonlinearInterpolationResult,
    NonlinearParameterResult,
    NonlinearResidualPoint,
)
from app.stats.regression_checks import residual_assumption_checks

NOTE = (
    "This t test uses SE_difference = sqrt(SE_A^2 + SE_B^2) and "
    "df = df_A + df_B; it assumes similar residual variance and sample sizes."
)


def _fit_result(fit: NonlinearFit) -> NonlinearFitResult:
    return NonlinearFitResult(
        available=fit.available,
        equation=fit.equation,
        equation_label=fit.equation_label,
        formula=fit.formula,
        n=fit.n,
        parameter_count=fit.parameter_count,
        fitted_parameter_count=fit.fitted_parameter_count,
        residual_degrees_of_freedom=fit.residual_degrees_of_freedom,
        initial_values=fit.initial_values or {},
        parameters=[
            NonlinearParameterResult(
                name=parameter.name,
                estimate=parameter.estimate,
                standard_error=parameter.standard_error,
                t=parameter.t,
                p_value=parameter.p_value,
                ci_lower=parameter.ci_lower,
                ci_upper=parameter.ci_upper,
                fixed=parameter.fixed,
            )
            for parameter in fit.parameters
        ],
        r_squared=fit.r_squared,
        adjusted_r_squared=fit.adjusted_r_squared,
        residual_standard_error=fit.residual_standard_error,
        curve=[NonlinearCurvePoint(x=x, y=y) for x, y in fit.curve],
        confidence_band=[
            NonlinearBandPoint(x=point.x, lower=point.lower, upper=point.upper)
            for point in fit.confidence_band
        ],
        prediction_band=[
            NonlinearBandPoint(x=point.x, lower=point.lower, upper=point.upper)
            for point in fit.prediction_band
        ],
        residual_points=[
            NonlinearResidualPoint(
                x=point.x,
                fitted=point.fitted,
                residual=point.residual,
                standardized_residual=point.standardized_residual,
            )
            for point in fit.residual_points
        ],
        interpolations=[
            NonlinearInterpolationResult(
                target_y=point.target_y,
                x=point.x,
                ci_lower=point.ci_lower,
                ci_upper=point.ci_upper,
            )
            for point in fit.interpolations
        ],
        domain_out_pairs=fit.domain_out_pairs,
        note=fit.note,
    )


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


def _parameter_values(fit: NonlinearFit, parameter: str) -> tuple[float, float | None, int | None]:
    entry = next((item for item in fit.parameters if item.name == parameter), None)
    if entry is None:
        return math.nan, None, fit.residual_degrees_of_freedom
    return entry.estimate, entry.standard_error, fit.residual_degrees_of_freedom


def _unavailable_test(note: str) -> NonlinearParameterComparisonTest:
    return NonlinearParameterComparisonTest(available=False, note=note)


def _compare(
    fits: list[NonlinearFit],
    parameter: str,
    confidence_level: float,
) -> NonlinearParameterComparisonTest:
    if not all(fit.available for fit in fits):
        return _unavailable_test(
            "The comparison is not available because one or both fits are unavailable."
        )
    estimate_a, se_a, df_a = _parameter_values(fits[0], parameter)
    estimate_b, se_b, df_b = _parameter_values(fits[1], parameter)
    if (
        se_a is None
        or se_b is None
        or not (math.isfinite(se_a) and math.isfinite(se_b))
        or se_a <= 0.0
        or se_b <= 0.0
    ):
        return _unavailable_test(
            f"The comparison is not available because the standard error for {parameter} "
            "is zero or not finite in one or both fits."
        )
    if df_a is None or df_b is None or df_a + df_b <= 0:
        return _unavailable_test(
            "The comparison is not available because the degrees of freedom are not positive."
        )
    difference = estimate_a - estimate_b
    se_difference = math.sqrt(se_a * se_a + se_b * se_b)
    df = df_a + df_b
    if not all(math.isfinite(value) for value in (difference, se_difference)) or se_difference <= 0:
        return _unavailable_test(
            "The comparison is not available because the results are not finite."
        )
    t_value = difference / se_difference
    p_value = float(2.0 * stats.t.sf(abs(t_value), df))
    t_critical = float(stats.t.ppf((1.0 + confidence_level) / 2.0, df))
    ci_lower = difference - t_critical * se_difference
    ci_upper = difference + t_critical * se_difference
    if not all(math.isfinite(value) for value in (t_value, p_value, ci_lower, ci_upper)):
        return _unavailable_test(
            "The comparison is not available because the results are not finite."
        )
    return NonlinearParameterComparisonTest(
        available=True,
        estimate_a=estimate_a,
        standard_error_a=se_a,
        df_a=df_a,
        estimate_b=estimate_b,
        standard_error_b=se_b,
        df_b=df_b,
        difference=difference,
        standard_error_difference=se_difference,
        t=t_value,
        df=df,
        p_value=p_value,
        ci_lower=ci_lower,
        ci_upper=ci_upper,
        note=NOTE,
    )


def compute_nonlinear_parameter_comparison(
    data: NonlinearParameterComparisonInput,
    params: NonlinearParameterComparisonParams,
) -> NonlinearParameterComparisonResult:
    """Compare one fitted nonlinear parameter between two Y columns."""
    if data.kind != "xy":
        raise NonlinearParameterComparisonInputError(
            "Nonlinear parameter comparison is supported for XY tables."
        )
    if not data.columns:
        raise NonlinearParameterComparisonInputError("The table has no columns.")
    if any(column.role not in {"x", "y"} for column in data.columns):
        raise NonlinearParameterComparisonInputError("XY tables only allow x and y columns.")
    x_indices = [index for index, column in enumerate(data.columns) if column.role == "x"]
    y_indices = [index for index, column in enumerate(data.columns) if column.role == "y"]
    if len(x_indices) != 1:
        raise NonlinearParameterComparisonInputError(
            "Nonlinear parameter comparison requires exactly one X column; "
            f"this table has {len(x_indices)}."
        )
    if len(y_indices) != 2:
        raise NonlinearParameterComparisonInputError(
            "Nonlinear parameter comparison requires exactly two Y columns; "
            f"this table has {len(y_indices)}."
        )

    x_index = x_indices[0]
    x_title = data.columns[x_index].title
    datasets: list[NonlinearParameterComparisonDataset] = []
    fits: list[NonlinearFit] = []
    checks: list[AssumptionCheck] = []
    for y_index in y_indices:
        title = data.columns[y_index].title
        pairs, missing, non_numeric = _extract_pairs(data.rows, x_index, y_index)
        xs = np.asarray([pair[0] for pair in pairs], dtype=float)
        ys = np.asarray([pair[1] for pair in pairs], dtype=float)
        fit = fit_nonlinear(
            xs,
            ys,
            params.equation,
            params.confidence_level,
            None,
            params.fixed_values,
            params.bounds,
            None,
            "none",
            "wald",
        )
        fits.append(fit)
        residuals = list(fit.residuals)
        normality = shapiro_wilk(np.asarray(residuals, dtype=float))
        runs_test = sign_runs_test(residuals)
        diagnostics = ResidualDiagnostics(
            shapiro_wilk_statistic=normality.statistic if normality.available else None,
            shapiro_wilk_p_value=normality.p_value if normality.available else None,
            runs=runs_test.runs,
            expected_runs=runs_test.expected_runs,
            runs_z=runs_test.runs_z,
            runs_p_value=runs_test.p_value,
            residuals=residuals,
        )
        datasets.append(
            NonlinearParameterComparisonDataset(
                column_index=y_index,
                title=title,
                n_pairs=len(pairs),
                missing_pairs=missing,
                non_numeric_pairs=non_numeric,
                fit=_fit_result(fit),
                diagnostics=diagnostics,
            )
        )
        checks.extend(
            residual_assumption_checks(
                title,
                diagnostics.shapiro_wilk_p_value,
                diagnostics.runs_p_value,
                params.alpha,
            )
        )

    comparison = _compare(fits, params.parameter, params.confidence_level)
    title_a, title_b = datasets[0].title, datasets[1].title
    if comparison.available:
        assert comparison.estimate_a is not None and comparison.estimate_b is not None
        assert comparison.difference is not None and comparison.df is not None
        assert comparison.ci_lower is not None and comparison.ci_upper is not None
        assert comparison.t is not None and comparison.p_value is not None
        percent = f"{params.confidence_level * 100:g}%"
        summary = (
            f"{title_a} and {title_b} vs {x_title}: "
            f"{fits[0].equation_label} {params.parameter} estimates "
            f"{comparison.estimate_a:.4g} and {comparison.estimate_b:.4g}; "
            f"difference (A - B) = {comparison.difference:.4g} "
            f"(CI {comparison.ci_lower:.4g} to {comparison.ci_upper:.4g}, {percent}), "
            f"t({comparison.df}) = {comparison.t:.4g}, p = {comparison.p_value:.4g}."
        )
    else:
        summary = (
            f"{title_a} and {title_b} vs {x_title}: "
            f"{params.parameter} comparison is not available; see notes."
        )

    return NonlinearParameterComparisonResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        x_column_index=x_index,
        x_column_title=x_title,
        datasets=datasets,
        comparison=comparison,
        checks=checks,
        summary=summary,
    )


__all__ = ["compute_nonlinear_parameter_comparison"]
