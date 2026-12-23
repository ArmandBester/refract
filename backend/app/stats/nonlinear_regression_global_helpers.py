"""Helpers for shared-parameter global nonlinear regression."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy import stats

from app.stats.common import (
    AssumptionCheck,
    NormalityTest,
    ResidualDiagnostics,
)
from app.stats.nonlinear_regression_equations import EquationDefinition
from app.stats.nonlinear_regression_fit import BOUND_TOLERANCE
from app.stats.nonlinear_regression_models import (
    NonlinearGlobalFitResult,
    NonlinearGlobalYResult,
    NonlinearParameterResult,
    NonlinearRegressionInput,
    NonlinearRegressionParams,
    NonlinearRegressionResult,
)
from app.stats.regression_checks import residual_assumption_checks


@dataclass(frozen=True)
class YSeriesData:
    column_index: int
    title: str
    xs: np.ndarray
    ys: np.ndarray
    n_pairs: int
    missing_pairs: int
    non_numeric_pairs: int


def near_bound(value: float, bound: float) -> bool:
    return math.isfinite(bound) and abs(value - bound) <= BOUND_TOLERANCE * max(
        1.0, abs(bound)
    )


def empty_y_results(
    series: list[YSeriesData],
    x_title: str,
) -> list[NonlinearGlobalYResult]:
    return [
        NonlinearGlobalYResult(
            column_index=item.column_index,
            title=item.title,
            n_pairs=item.n_pairs,
            missing_pairs=item.missing_pairs,
            non_numeric_pairs=item.non_numeric_pairs,
            x_title=x_title,
            diagnostics=ResidualDiagnostics(),
        )
        for item in series
    ]


def build_checks(
    y_results: list[NonlinearGlobalYResult],
    alpha: float,
    pooled_normality: NormalityTest | None,
) -> list[AssumptionCheck]:
    checks = [
        check
        for yr in y_results
        for check in residual_assumption_checks(
            yr.title,
            yr.diagnostics.shapiro_wilk_p_value,
            yr.diagnostics.runs_p_value,
            alpha,
        )
    ]
    if pooled_normality is None or not pooled_normality.available:
        detail = (
            "Pooled residuals are not available."
            if pooled_normality is None
            else (pooled_normality.note or "Shapiro-Wilk is not available.")
        )
        checks.append(
            AssumptionCheck(
                name="Pooled residuals normality",
                status="not_applicable",
                detail=detail,
            )
        )
        return checks
    p_value = pooled_normality.p_value
    assert p_value is not None
    if p_value < alpha:
        checks.append(
            AssumptionCheck(
                name="Pooled residuals normality",
                status="warning",
                detail=(
                    f"Pooled residuals deviate from normality at alpha = {alpha:g} "
                    f"(Shapiro-Wilk p = {p_value:.4g})."
                ),
            )
        )
    else:
        checks.append(
            AssumptionCheck(
                name="Pooled residuals normality",
                status="passed",
                detail=(
                    f"No evidence of non-normal pooled residuals at alpha = {alpha:g} "
                    f"(Shapiro-Wilk p = {p_value:.4g})."
                ),
            )
        )
    return checks


def global_summary(fit: NonlinearGlobalFitResult, shared_names: list[str]) -> str:
    shared_text = ", ".join(shared_names)
    if fit.available and fit.r_squared is not None:
        return (
            f"Global fit ({fit.y_count} Y columns, shared {shared_text}): "
            f"{fit.equation_label}, R squared = {fit.r_squared:.4g} (n = {fit.n})."
        )
    if fit.available:
        return (
            f"Global fit ({fit.y_count} Y columns, shared {shared_text}): "
            f"{fit.equation_label} (n = {fit.n})."
        )
    reason = f": {fit.note}" if fit.note else "."
    return f"Global fit: not available (n = {fit.n}){reason}"


def unavailable_global(
    data: NonlinearRegressionInput,
    params: NonlinearRegressionParams,
    x_index: int,
    x_title: str,
    definition: EquationDefinition,
    series: list[YSeriesData],
    fitted_count: int,
    shared_names: list[str],
    note: str,
    initial_values: dict[str, float] | None = None,
) -> NonlinearRegressionResult:
    y_results = empty_y_results(series, x_title)
    fit = NonlinearGlobalFitResult(
        available=False,
        equation=definition.key,
        equation_label=definition.label,
        formula=definition.formula,
        n=sum(item.n_pairs for item in series),
        y_count=len(series),
        parameter_count=len(definition.parameters),
        fitted_parameter_count=fitted_count,
        initial_values=initial_values or {},
        note=note,
    )
    return NonlinearRegressionResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        x_column_index=x_index,
        x_column_title=x_title,
        y_results=[],
        global_fit=fit,
        global_y_results=y_results,
        checks=build_checks(y_results, params.alpha, None),
        summary=global_summary(fit, shared_names),
    )


def parameter_result(
    name: str,
    estimate: float,
    standard_error: float | None,
    df: int,
    t_critical: float,
) -> NonlinearParameterResult:
    if standard_error is None:
        return NonlinearParameterResult(name=name, estimate=estimate)
    if standard_error > 0.0:
        t_value = estimate / standard_error
        return NonlinearParameterResult(
            name=name,
            estimate=estimate,
            standard_error=standard_error,
            t=t_value,
            p_value=float(2.0 * stats.t.sf(abs(t_value), df)),
            ci_lower=estimate - t_critical * standard_error,
            ci_upper=estimate + t_critical * standard_error,
        )
    return NonlinearParameterResult(
        name=name,
        estimate=estimate,
        standard_error=standard_error,
        ci_lower=estimate,
        ci_upper=estimate,
    )


__all__ = [
    "YSeriesData",
    "build_checks",
    "empty_y_results",
    "global_summary",
    "near_bound",
    "parameter_result",
    "unavailable_global",
]
