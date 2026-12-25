"""Pure computation for one-click nonlinear regression."""

from __future__ import annotations

import numpy as np

from app.stats.column_data import cell_at, classify_cell
from app.stats.common import AssumptionCheck, ResidualDiagnostics, shapiro_wilk, sign_runs_test
from app.stats.nonlinear_regression_custom import resolve_equation
from app.stats.nonlinear_regression_fit import NonlinearFit, fit_nonlinear
from app.stats.nonlinear_regression_global import fit_global_nonlinear
from app.stats.nonlinear_regression_global_helpers import (
    YSeriesData,
    build_checks,
    global_summary,
)
from app.stats.nonlinear_regression_models import (
    NonlinearBandPoint,
    NonlinearCurvePoint,
    NonlinearFitResult,
    NonlinearInterpolationResult,
    NonlinearParameterResult,
    NonlinearRegressionInput,
    NonlinearRegressionInputError,
    NonlinearRegressionParams,
    NonlinearRegressionResult,
    NonlinearRegressionYResult,
    NonlinearResidualPoint,
)
from app.stats.regression_checks import residual_assumption_checks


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
        rout=fit.rout,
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


def compute_global_nonlinear(
    data: NonlinearRegressionInput,
    params: NonlinearRegressionParams,
    x_index: int,
    x_title: str,
    series: list[YSeriesData],
) -> NonlinearRegressionResult:
    """Return the analysis result for a shared-parameter global fit."""
    resolved = resolve_equation(params.equation, params.custom_equation)
    shared_set = set(params.shared_parameters or [])
    shared_names = [name for name in resolved.parameters if name in shared_set]
    computation = fit_global_nonlinear(
        equation=params.equation,
        confidence_level=params.confidence_level,
        initial_values=params.initial_values,
        fixed_values=params.fixed_values,
        bounds=params.bounds,
        shared_parameters=params.shared_parameters or [],
        x_title=x_title,
        series=series,
        interpolation_y=params.interpolation_y,
        weight_by=params.weight_by,
        ci_method=params.ci_method,
        custom_equation=params.custom_equation,
    )
    return NonlinearRegressionResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        x_column_index=x_index,
        x_column_title=x_title,
        y_results=[],
        global_fit=computation.fit,
        global_y_results=computation.y_results,
        checks=build_checks(computation.y_results, params.alpha, computation.pooled_normality),
        summary=global_summary(computation.fit, shared_names),
    )


def compute_nonlinear_regression(
    data: NonlinearRegressionInput,
    params: NonlinearRegressionParams,
) -> NonlinearRegressionResult:
    if data.kind != "xy":
        raise NonlinearRegressionInputError("Nonlinear regression is supported for XY tables.")
    if not data.columns:
        raise NonlinearRegressionInputError("The table has no columns.")
    if any(column.role not in {"x", "y"} for column in data.columns):
        raise NonlinearRegressionInputError("XY tables only allow x and y columns.")

    x_indices = [i for i, c in enumerate(data.columns) if c.role == "x"]
    y_indices = [i for i, c in enumerate(data.columns) if c.role == "y"]
    if len(x_indices) != 1:
        raise NonlinearRegressionInputError(
            f"Nonlinear regression requires exactly one X column; this table has {len(x_indices)}."
        )
    if not y_indices:
        raise NonlinearRegressionInputError("Nonlinear regression requires at least one Y column.")
    if params.shared_parameters and len(y_indices) < 2:
        raise NonlinearRegressionInputError("Shared parameters require at least two Y columns.")

    x_index = x_indices[0]
    x_title = data.columns[x_index].title
    series: list[YSeriesData] = []
    series_row_indices: list[list[int]] = []
    for y_index in y_indices:
        y_title = data.columns[y_index].title
        pairs: list[tuple[float, float]] = []
        row_ids: list[int] = []
        missing_pairs = 0
        non_numeric_pairs = 0
        for row_index, row in enumerate(data.rows):
            x_kind, x_value = classify_cell(cell_at(row, x_index))
            y_kind, y_value = classify_cell(cell_at(row, y_index))
            if (
                x_kind == "value"
                and y_kind == "value"
                and x_value is not None
                and y_value is not None
            ):
                pairs.append((x_value, y_value))
                row_ids.append(row_index)
            elif x_kind == "non_numeric" or y_kind == "non_numeric":
                non_numeric_pairs += 1
            else:
                missing_pairs += 1
        series.append(
            YSeriesData(
                column_index=y_index,
                title=y_title,
                xs=np.asarray([pair[0] for pair in pairs], dtype=float),
                ys=np.asarray([pair[1] for pair in pairs], dtype=float),
                n_pairs=len(pairs),
                missing_pairs=missing_pairs,
                non_numeric_pairs=non_numeric_pairs,
            )
        )
        series_row_indices.append(row_ids)

    if params.shared_parameters:
        return compute_global_nonlinear(data, params, x_index, x_title, series)

    y_results: list[NonlinearRegressionYResult] = []
    for item, row_ids in zip(series, series_row_indices, strict=True):
        fit = fit_nonlinear(
            item.xs,
            item.ys,
            params.equation,
            params.confidence_level,
            params.initial_values,
            params.fixed_values,
            params.bounds,
            params.interpolation_y,
            params.weight_by,
            params.ci_method,
            params.robust_method,
            params.rout_q,
            row_ids,
            params.custom_equation,
        )
        residuals_list = list(fit.residuals)
        normality = shapiro_wilk(np.asarray(residuals_list, dtype=float))
        runs_test = sign_runs_test(residuals_list)
        y_results.append(
            NonlinearRegressionYResult(
                column_index=item.column_index,
                title=item.title,
                n_pairs=item.n_pairs,
                missing_pairs=item.missing_pairs,
                non_numeric_pairs=item.non_numeric_pairs,
                weighted_out_pairs=fit.weighted_out_pairs,
                domain_out_pairs=fit.domain_out_pairs,
                x_title=x_title,
                fit=_fit_result(fit),
                diagnostics=ResidualDiagnostics(
                    shapiro_wilk_statistic=normality.statistic if normality.available else None,
                    shapiro_wilk_p_value=normality.p_value if normality.available else None,
                    runs=runs_test.runs,
                    expected_runs=runs_test.expected_runs,
                    runs_z=runs_test.runs_z,
                    runs_p_value=runs_test.p_value,
                    residuals=residuals_list,
                ),
            )
        )

    checks: list[AssumptionCheck] = []
    for yr in y_results:
        checks.extend(
            residual_assumption_checks(
                yr.title,
                yr.diagnostics.shapiro_wilk_p_value,
                yr.diagnostics.runs_p_value,
                params.alpha,
            )
        )
        checks.append(_rout_check(yr.title, params, yr.fit))
    return NonlinearRegressionResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        x_column_index=x_index,
        x_column_title=x_title,
        y_results=y_results,
        checks=checks,
        summary=_summary(y_results),
    )


def _rout_check(
    title: str, params: NonlinearRegressionParams, fit: NonlinearFitResult
) -> AssumptionCheck:
    name = f"{title}: ROUT outliers"
    if params.robust_method != "rout":
        return AssumptionCheck(
            name=name,
            status="not_applicable",
            detail="ROUT robust fitting was not requested.",
        )
    rout = fit.rout
    if rout is None:
        return AssumptionCheck(
            name=name,
            status="not_applicable",
            detail=fit.note or "ROUT outlier detection is not available.",
        )
    if rout.outlier_count > 0:
        return AssumptionCheck(
            name=name,
            status="warning",
            detail=f"ROUT flagged {rout.outlier_count} outlier(s) at q = {rout.q:g}.",
        )
    return AssumptionCheck(
        name=name,
        status="passed",
        detail=f"ROUT flagged no outliers at q = {rout.q:g}.",
    )


def _summary(y_results: list[NonlinearRegressionYResult]) -> str:
    parts: list[str] = []
    for yr in y_results:
        fit = yr.fit
        if fit.available and fit.r_squared is not None:
            text = (
                f"{yr.title}: {fit.equation_label}, R squared = {fit.r_squared:.4g} "
                f"(n = {yr.n_pairs})."
            )
        elif fit.available:
            text = f"{yr.title}: {fit.equation_label} (n = {yr.n_pairs})."
        else:
            reason = f": {fit.note}" if fit.note else "."
            text = f"{yr.title}: not available (n = {yr.n_pairs}){reason}"
        rout = fit.rout
        if fit.available and rout is not None:
            if rout.outlier_count > 0:
                text += (
                    f" ROUT removed {rout.outlier_count} outlier(s) at q = {rout.q:g} "
                    "before refitting."
                )
            else:
                text += f" ROUT flagged no outliers at q = {rout.q:g}."
        parts.append(text)
    return " ".join(parts)


__all__ = ["compute_nonlinear_regression"]
