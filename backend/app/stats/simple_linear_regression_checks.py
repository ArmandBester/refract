"""Assumption checks for simple linear regression."""

from __future__ import annotations

from app.stats.common import AssumptionCheck
from app.stats.simple_linear_regression_models import (
    SimpleLinearRegressionParams,
    SimpleLinearRegressionYResult,
)


def _assumption_check(
    name: str,
    p_value: float | None,
    alpha: float,
    *,
    test: str,
    missing: str,
    warning: str,
    passed: str,
) -> AssumptionCheck:
    if p_value is None:
        return AssumptionCheck(name=name, status="not_applicable", detail=missing)
    if p_value < alpha:
        return AssumptionCheck(
            name=name,
            status="warning",
            detail=f"{warning} at alpha = {alpha:g} ({test} p = {p_value:.4g}).",
        )
    return AssumptionCheck(
        name=name,
        status="passed",
        detail=f"{passed} at alpha = {alpha:g} ({test} p = {p_value:.4g}).",
    )


def build_checks(
    y_results: list[SimpleLinearRegressionYResult],
    params: SimpleLinearRegressionParams,
) -> list[AssumptionCheck]:
    alpha = params.alpha
    return [
        check
        for yr in y_results
        for check in (
            _assumption_check(
                f"{yr.title}: residual normality",
                yr.diagnostics.shapiro_wilk_p_value,
                alpha,
                test="Shapiro-Wilk",
                missing="Shapiro-Wilk is not available.",
                warning="Residuals deviate from normality",
                passed="No evidence of non-normal residuals",
            ),
            _assumption_check(
                f"{yr.title}: residual independence",
                yr.diagnostics.runs_p_value,
                alpha,
                test="runs test",
                missing="The runs test is not available.",
                warning="Residuals may not be independent",
                passed="No evidence of dependent residuals",
            ),
        )
    ]
