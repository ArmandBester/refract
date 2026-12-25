"""Pure computation for nonlinear model comparison."""

from __future__ import annotations

import numpy as np

from app.stats.column_data import cell_at, classify_cell
from app.stats.common import shapiro_wilk, sign_runs_test
from app.stats.nonlinear_model_comparison_models import (
    NonlinearModelComparisonFit,
    NonlinearModelComparisonInputError,
    NonlinearModelComparisonParams,
    NonlinearModelComparisonResult,
    NonlinearModelComparisonYResult,
    NonlinearModelSpec,
)
from app.stats.nonlinear_model_comparison_stats import (
    compare_aicc,
    information_criteria,
    nested_f_test,
)
from app.stats.nonlinear_regression_fit import NonlinearFit, fit_nonlinear
from app.stats.nonlinear_regression_global_helpers import YSeriesData
from app.stats.nonlinear_regression_models import (
    NonlinearCurvePoint,
    NonlinearParameterResult,
    NonlinearRegressionInput,
    NonlinearResidualPoint,
)
from app.stats.nonlinear_regression_weights import apply_weights
from app.stats.regression_checks import residual_assumption_checks


def _parameter_results(fit: NonlinearFit) -> list[NonlinearParameterResult]:
    return [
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
    ]


def _fit_result(fit: NonlinearFit, sum_log_weights: float) -> NonlinearModelComparisonFit:
    rss: float | None = None
    aic: float | None = None
    aicc: float | None = None
    note = fit.note
    if fit.available:
        rss = float(sum(value * value for value in fit.residuals))
        aic, aicc, aicc_note = information_criteria(
            fit.n,
            rss,
            sum_log_weights,
            fit.fitted_parameter_count,
        )
        if aicc_note:
            note = f"{note} {aicc_note}" if note else aicc_note
    return NonlinearModelComparisonFit(
        available=fit.available,
        equation=fit.equation,
        equation_label=fit.equation_label,
        formula=fit.formula,
        n=fit.n,
        parameter_count=fit.parameter_count,
        fitted_parameter_count=fit.fitted_parameter_count,
        residual_degrees_of_freedom=fit.residual_degrees_of_freedom,
        initial_values=fit.initial_values or {},
        parameters=_parameter_results(fit),
        curve=[NonlinearCurvePoint(x=x, y=y) for x, y in fit.curve],
        residual_points=[
            NonlinearResidualPoint(
                x=point.x,
                fitted=point.fitted,
                residual=point.residual,
                standardized_residual=point.standardized_residual,
            )
            for point in fit.residual_points
        ],
        rss=rss,
        r_squared=fit.r_squared,
        adjusted_r_squared=fit.adjusted_r_squared,
        residual_standard_error=fit.residual_standard_error,
        aic=aic,
        aicc=aicc,
        note=note,
    )


def _fit_model(
    item: YSeriesData,
    spec: NonlinearModelSpec,
    params: NonlinearModelComparisonParams,
) -> NonlinearFit:
    return fit_nonlinear(
        item.xs,
        item.ys,
        spec.equation,
        params.confidence_level,
        spec.initial_values,
        spec.fixed_values,
        spec.bounds,
        None,
        params.weight_by,
        custom_equation=spec.custom_equation,
    )


def _summary(y_results: list[NonlinearModelComparisonYResult]) -> str:
    parts: list[str] = []
    for yr in y_results:
        a = yr.model_a
        b = yr.model_b
        if not (a.available and b.available):
            parts.append(
                f"{yr.title}: comparison not available because one or both "
                "models could not be fitted."
            )
            continue
        a_text = f"{a.aicc:.4g}" if a.aicc is not None else "not available"
        b_text = f"{b.aicc:.4g}" if b.aicc is not None else "not available"
        text = (
            f"{yr.title}: model A ({a.equation_label}) AICc = {a_text}, "
            f"model B ({b.equation_label}) AICc = {b_text}."
        )
        comparison = yr.aicc_comparison
        if comparison.available:
            if comparison.preferred == "a":
                text += f" Preferred model A (delta AICc = {comparison.delta_aicc_b:.4g})."
            elif comparison.preferred == "b":
                text += f" Preferred model B (delta AICc = {comparison.delta_aicc_a:.4g})."
            else:
                text += " The models have equal AICc."
        f_result = yr.extra_sum_of_squares_f
        if f_result.available and f_result.f is not None and f_result.p_value is not None:
            text += (
                f" Extra sum-of-squares F({f_result.df_numerator}, "
                f"{f_result.df_denominator}) = {f_result.f:.4g}, "
                f"p = {f_result.p_value:.4g}."
            )
        parts.append(text)
    return " ".join(parts)


def compute_nonlinear_model_comparison(
    data: NonlinearRegressionInput,
    params: NonlinearModelComparisonParams,
) -> NonlinearModelComparisonResult:
    """Compare two explicit nonlinear models separately for each Y column."""
    if data.kind != "xy":
        raise NonlinearModelComparisonInputError(
            "Nonlinear model comparison is supported for XY tables."
        )
    if not data.columns:
        raise NonlinearModelComparisonInputError("The table has no columns.")
    if any(column.role not in {"x", "y"} for column in data.columns):
        raise NonlinearModelComparisonInputError("XY tables only allow x and y columns.")
    x_indices = [i for i, column in enumerate(data.columns) if column.role == "x"]
    y_indices = [i for i, column in enumerate(data.columns) if column.role == "y"]
    if len(x_indices) != 1:
        raise NonlinearModelComparisonInputError(
            f"Nonlinear model comparison requires exactly one X column; "
            f"this table has {len(x_indices)}."
        )
    if not y_indices:
        raise NonlinearModelComparisonInputError(
            "Nonlinear model comparison requires at least one Y column."
        )

    x_index = x_indices[0]
    x_title = data.columns[x_index].title
    y_results: list[NonlinearModelComparisonYResult] = []
    checks = []
    for y_index in y_indices:
        title = data.columns[y_index].title
        pairs: list[tuple[float, float]] = []
        missing_pairs = 0
        non_numeric_pairs = 0
        for row in data.rows:
            x_kind, x_value = classify_cell(cell_at(row, x_index))
            y_kind, y_value = classify_cell(cell_at(row, y_index))
            if (
                x_kind == "value"
                and y_kind == "value"
                and x_value is not None
                and y_value is not None
            ):
                pairs.append((x_value, y_value))
            elif x_kind == "non_numeric" or y_kind == "non_numeric":
                non_numeric_pairs += 1
            else:
                missing_pairs += 1
        item = YSeriesData(
            column_index=y_index,
            title=title,
            xs=np.asarray([pair[0] for pair in pairs], dtype=float),
            ys=np.asarray([pair[1] for pair in pairs], dtype=float),
            n_pairs=len(pairs),
            missing_pairs=missing_pairs,
            non_numeric_pairs=non_numeric_pairs,
        )
        weighted_rows_a = apply_weights(params.weight_by, item.xs, item.ys, params.model_a.equation)
        weighted_rows_b = apply_weights(params.weight_by, item.xs, item.ys, params.model_b.equation)
        sum_log_weights_a = float(np.sum(np.log(weighted_rows_a.weights)))
        sum_log_weights_b = float(np.sum(np.log(weighted_rows_b.weights)))
        fit_a = _fit_model(item, params.model_a, params)
        fit_b = _fit_model(item, params.model_b, params)
        model_a = _fit_result(fit_a, sum_log_weights_a)
        model_b = _fit_result(fit_b, sum_log_weights_b)
        raw_fit = fit_a if fit_a.residual_points else fit_b
        observations = [
            NonlinearCurvePoint(x=point.x, y=point.fitted + point.residual)
            for point in raw_fit.residual_points
        ]
        aicc_comparison = compare_aicc(model_a.aicc, model_b.aicc)
        f_result = nested_f_test(
            params.nested,
            available_a=model_a.available,
            available_b=model_b.available,
            n_a=model_a.n,
            n_b=model_b.n,
            fitted_a=model_a.fitted_parameter_count,
            fitted_b=model_b.fitted_parameter_count,
            rss_a=model_a.rss,
            rss_b=model_b.rss,
        )
        diagnostics_and_fits = (
            ("model A", fit_a),
            ("model B", fit_b),
        )
        for label, fit in diagnostics_and_fits:
            residuals_list = list(fit.residuals)
            normality = shapiro_wilk(np.asarray(residuals_list, dtype=float))
            runs_test = sign_runs_test(residuals_list)
            checks.extend(
                residual_assumption_checks(
                    f"{title} ({label})",
                    normality.p_value if normality.available else None,
                    runs_test.p_value,
                    params.alpha,
                )
            )
        y_results.append(
            NonlinearModelComparisonYResult(
                column_index=y_index,
                title=title,
                n_pairs=item.n_pairs,
                missing_pairs=missing_pairs,
                non_numeric_pairs=non_numeric_pairs,
                weighted_out_pairs=fit_a.weighted_out_pairs,
                domain_out_pairs=fit_a.domain_out_pairs,
                x_title=x_title,
                observations=observations,
                model_a=model_a,
                model_b=model_b,
                aicc_comparison=aicc_comparison,
                extra_sum_of_squares_f=f_result,
            )
        )

    return NonlinearModelComparisonResult(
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


__all__ = ["compute_nonlinear_model_comparison"]
