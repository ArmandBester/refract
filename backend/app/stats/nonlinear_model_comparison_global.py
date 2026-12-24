"""Pure computation for shared-parameter global model comparison."""

from __future__ import annotations

import numpy as np

from app.stats.column_data import cell_at, classify_cell
from app.stats.common import AssumptionCheck, CheckStatus
from app.stats.nonlinear_model_comparison_global_fit import (
    GlobalComparisonComputation,
    fit_global_comparison_model,
)
from app.stats.nonlinear_model_comparison_global_models import (
    GlobalComparisonFitResult,
    GlobalNonlinearModelComparisonInputError,
    GlobalNonlinearModelComparisonParams,
    GlobalNonlinearModelComparisonResult,
    global_fitted_parameter_count,
)
from app.stats.nonlinear_model_comparison_stats import (
    compare_aicc,
    nested_f_test,
)
from app.stats.nonlinear_regression_global_helpers import YSeriesData
from app.stats.nonlinear_regression_models import NonlinearRegressionInput
from app.stats.regression_checks import residual_assumption_checks


def _model_checks(
    model: GlobalComparisonFitResult,
    label: str,
    computation: GlobalComparisonComputation,
    alpha: float,
) -> list[AssumptionCheck]:
    checks = [
        check
        for yr in model.y_results
        for check in residual_assumption_checks(
            f"{yr.title} ({label})",
            yr.diagnostics.shapiro_wilk_p_value,
            yr.diagnostics.runs_p_value,
            alpha,
        )
    ]
    pooled = computation.pooled_normality
    name = f"{label}: pooled residuals normality"
    if pooled is None or not pooled.available:
        detail = (
            f"The {label} fit is not available."
            if pooled is None
            else (pooled.note or "Shapiro-Wilk is not available.")
        )
        checks.append(
            AssumptionCheck(
                name=name,
                status="not_applicable",
                detail=detail,
            )
        )
        return checks
    p_value = pooled.p_value
    assert p_value is not None
    status: CheckStatus
    if p_value < alpha:
        status = "warning"
        detail = (
            f"Pooled residuals deviate from normality at alpha = {alpha:g} "
            f"(Shapiro-Wilk p = {p_value:.4g})."
        )
    else:
        status = "passed"
        detail = (
            f"No evidence of non-normal pooled residuals at alpha = {alpha:g} "
            f"(Shapiro-Wilk p = {p_value:.4g})."
        )
    checks.append(AssumptionCheck(name=name, status=status, detail=detail))
    return checks


def _summary(
    model_a: GlobalComparisonFitResult,
    model_b: GlobalComparisonFitResult,
    result: GlobalNonlinearModelComparisonResult,
) -> str:
    if not (model_a.available and model_b.available):
        return "Global comparison not available because one or both models could not be fitted."
    a_text = f"{model_a.aicc:.4g}" if model_a.aicc is not None else "not available"
    b_text = f"{model_b.aicc:.4g}" if model_b.aicc is not None else "not available"
    text = (
        f"Global comparison ({model_a.y_count} Y columns): model A "
        f"({model_a.equation_label}) AICc = {a_text}, model B "
        f"({model_b.equation_label}) AICc = {b_text}."
    )
    comparison = result.aicc_comparison
    if comparison.available:
        if comparison.preferred == "a":
            text += f" Preferred model A (delta AICc = {comparison.delta_aicc_b:.4g})."
        elif comparison.preferred == "b":
            text += f" Preferred model B (delta AICc = {comparison.delta_aicc_a:.4g})."
        else:
            text += " The models have equal AICc."
    f_result = result.extra_sum_of_squares_f
    if f_result.available and f_result.f is not None and f_result.p_value is not None:
        text += (
            f" Extra sum-of-squares F({f_result.df_numerator}, "
            f"{f_result.df_denominator}) = {f_result.f:.4g}, "
            f"p = {f_result.p_value:.4g}."
        )
    return text


def compute_global_nonlinear_model_comparison(
    data: NonlinearRegressionInput,
    params: GlobalNonlinearModelComparisonParams,
) -> GlobalNonlinearModelComparisonResult:
    """Compare two shared-parameter global models across Y columns."""
    if data.kind != "xy":
        raise GlobalNonlinearModelComparisonInputError(
            "Global nonlinear model comparison is supported for XY tables."
        )
    if not data.columns:
        raise GlobalNonlinearModelComparisonInputError("The table has no columns.")
    if any(column.role not in {"x", "y"} for column in data.columns):
        raise GlobalNonlinearModelComparisonInputError("XY tables only allow x and y columns.")
    x_indices = [i for i, column in enumerate(data.columns) if column.role == "x"]
    y_indices = [i for i, column in enumerate(data.columns) if column.role == "y"]
    if len(x_indices) != 1:
        raise GlobalNonlinearModelComparisonInputError(
            f"Global nonlinear model comparison requires exactly one X column; "
            f"this table has {len(x_indices)}."
        )
    if len(y_indices) < 2:
        raise GlobalNonlinearModelComparisonInputError(
            "Global nonlinear model comparison requires at least two Y columns; "
            f"this table has {len(y_indices)}."
        )

    y_count = len(y_indices)
    fitted_a = global_fitted_parameter_count(params.model_a, y_count)
    fitted_b = global_fitted_parameter_count(params.model_b, y_count)
    if params.nested == "a_in_b" and fitted_a >= fitted_b:
        raise GlobalNonlinearModelComparisonInputError(
            "Model A nested in model B requires model A to have fewer fitted "
            "parameters than model B."
        )
    if params.nested == "b_in_a" and fitted_b >= fitted_a:
        raise GlobalNonlinearModelComparisonInputError(
            "Model B nested in model A requires model B to have fewer fitted "
            "parameters than model A."
        )

    x_index = x_indices[0]
    x_title = data.columns[x_index].title
    series: list[YSeriesData] = []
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
        series.append(
            YSeriesData(
                column_index=y_index,
                title=title,
                xs=np.asarray([pair[0] for pair in pairs], dtype=float),
                ys=np.asarray([pair[1] for pair in pairs], dtype=float),
                n_pairs=len(pairs),
                missing_pairs=missing_pairs,
                non_numeric_pairs=non_numeric_pairs,
            )
        )

    computation_a = fit_global_comparison_model(
        params.model_a,
        params.confidence_level,
        x_title,
        series,
        params.weight_by,
    )
    computation_b = fit_global_comparison_model(
        params.model_b,
        params.confidence_level,
        x_title,
        series,
        params.weight_by,
    )
    model_a = computation_a.fit
    model_b = computation_b.fit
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
    result = GlobalNonlinearModelComparisonResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        x_column_index=x_index,
        x_column_title=x_title,
        model_a=model_a,
        model_b=model_b,
        aicc_comparison=aicc_comparison,
        extra_sum_of_squares_f=f_result,
        checks=[],
        summary="",
    )
    result.checks = _model_checks(model_a, "model A", computation_a, params.alpha) + _model_checks(
        model_b, "model B", computation_b, params.alpha
    )
    result.summary = _summary(model_a, model_b, result)
    return result


__all__ = ["compute_global_nonlinear_model_comparison"]
