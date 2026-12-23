"""Assumption checks for simple linear regression."""

from __future__ import annotations

from app.stats.common import AssumptionCheck
from app.stats.simple_linear_regression_models import (
    SimpleLinearRegressionParams,
    SimpleLinearRegressionYResult,
)


def build_checks(
    y_results: list[SimpleLinearRegressionYResult],
    params: SimpleLinearRegressionParams,
) -> list[AssumptionCheck]:
    checks: list[AssumptionCheck] = []
    for yr in y_results:
        # Residual normality.
        p = yr.diagnostics.shapiro_wilk_p_value
        if p is None:
            checks.append(
                AssumptionCheck(
                    name=f"{yr.title}: residual normality",
                    status="not_applicable",
                    detail="Shapiro-Wilk is not available.",
                )
            )
        elif p < 0.05:
            checks.append(
                AssumptionCheck(
                    name=f"{yr.title}: residual normality",
                    status="warning",
                    detail=f"Residuals deviate from normality (Shapiro-Wilk p = {p:.4g}).",
                )
            )
        else:
            checks.append(
                AssumptionCheck(
                    name=f"{yr.title}: residual normality",
                    status="passed",
                    detail=f"No evidence of non-normal residuals (Shapiro-Wilk p = {p:.4g}).",
                )
            )
        # Runs test.
        rp = yr.diagnostics.runs_p_value
        if rp is None:
            checks.append(
                AssumptionCheck(
                    name=f"{yr.title}: residual independence",
                    status="not_applicable",
                    detail="The runs test is not available.",
                )
            )
        elif rp < 0.05:
            checks.append(
                AssumptionCheck(
                    name=f"{yr.title}: residual independence",
                    status="warning",
                    detail=f"Residuals may not be independent (runs test p = {rp:.4g}).",
                )
            )
        else:
            checks.append(
                AssumptionCheck(
                    name=f"{yr.title}: residual independence",
                    status="passed",
                    detail=f"No evidence of dependent residuals (runs test p = {rp:.4g}).",
                )
            )
    return checks
