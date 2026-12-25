"""Helpers for shared-parameter global nonlinear regression."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

import numpy as np
from scipy import stats

from app.stats.common import (
    AssumptionCheck,
    CheckStatus,
    NormalityTest,
    ResidualDiagnostics,
)
from app.stats.nonlinear_regression_equations import (
    NonlinearEquation,
    evaluate_equation,
)
from app.stats.nonlinear_regression_models import (
    NonlinearGlobalFitResult,
    NonlinearGlobalYResult,
    NonlinearParameterResult,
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


@dataclass(frozen=True)
class GlobalFitComputation:
    fit: NonlinearGlobalFitResult
    y_results: list[NonlinearGlobalYResult]
    pooled_normality: NormalityTest | None = None


@dataclass(frozen=True)
class GlobalCurveEvaluator:
    equation: NonlinearEquation
    parameter_names: tuple[str, ...]
    fixed: dict[str, float]
    shared_set: set[str]
    shared_index: dict[str, int]
    per_y_index: dict[tuple[int, str], int]

    def curve(self, y_index: int, grid: np.ndarray, theta_vector: np.ndarray) -> np.ndarray:
        trial: dict[str, float] = {}
        for name in self.parameter_names:
            if name in self.fixed:
                trial[name] = self.fixed[name]
            elif name in self.shared_set:
                trial[name] = float(theta_vector[self.shared_index[name]])
            else:
                trial[name] = float(theta_vector[self.per_y_index[(y_index, name)]])
        return evaluate_equation(self.equation, grid, trial)


class YCheckSource(Protocol):
    @property
    def title(self) -> str: ...

    @property
    def diagnostics(self) -> ResidualDiagnostics: ...


def build_checks(
    y_results: Sequence[YCheckSource],
    alpha: float,
    pooled_normality: NormalityTest | None,
    label: str | None = None,
) -> list[AssumptionCheck]:
    prefix = f" ({label})" if label else ""
    pooled_name = f"{label}: pooled residuals normality" if label else "Pooled residuals normality"
    checks = [
        check
        for yr in y_results
        for check in residual_assumption_checks(
            f"{yr.title}{prefix}",
            yr.diagnostics.shapiro_wilk_p_value,
            yr.diagnostics.runs_p_value,
            alpha,
        )
    ]
    if pooled_normality is None or not pooled_normality.available:
        if pooled_normality is None:
            detail = (
                f"The {label} fit is not available."
                if label
                else "Pooled residuals are not available."
            )
        else:
            detail = pooled_normality.note or "Shapiro-Wilk is not available."
        checks.append(
            AssumptionCheck(
                name=pooled_name,
                status="not_applicable",
                detail=detail,
            )
        )
        return checks
    p_value = pooled_normality.p_value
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
    checks.append(
        AssumptionCheck(
            name=pooled_name,
            status=status,
            detail=detail,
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


def parameter_result(
    name: str,
    estimate: float,
    standard_error: float | None,
    df: int,
    t_critical: float,
    ci: tuple[float | None, float | None] | None = None,
) -> NonlinearParameterResult:
    if standard_error is None:
        return NonlinearParameterResult(name=name, estimate=estimate)
    if standard_error > 0.0:
        t_value = estimate / standard_error
        ci_lower, ci_upper = (
            ci
            if ci is not None
            else (
                estimate - t_critical * standard_error,
                estimate + t_critical * standard_error,
            )
        )
        return NonlinearParameterResult(
            name=name,
            estimate=estimate,
            standard_error=standard_error,
            t=t_value,
            p_value=float(2.0 * stats.t.sf(abs(t_value), df)),
            ci_lower=ci_lower,
            ci_upper=ci_upper,
        )
    ci_lower, ci_upper = ci if ci is not None else (estimate, estimate)
    return NonlinearParameterResult(
        name=name,
        estimate=estimate,
        standard_error=standard_error,
        ci_lower=ci_lower,
        ci_upper=ci_upper,
    )


__all__ = [
    "GlobalCurveEvaluator",
    "GlobalFitComputation",
    "YCheckSource",
    "YSeriesData",
    "build_checks",
    "global_summary",
    "parameter_result",
]
