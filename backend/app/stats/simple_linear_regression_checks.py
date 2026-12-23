"""Assumption checks for simple linear regression."""

from __future__ import annotations

from app.stats.common import AssumptionCheck
from app.stats.regression_checks import residual_assumption_checks
from app.stats.simple_linear_regression_models import (
    SimpleLinearRegressionParams,
    SimpleLinearRegressionYResult,
)


def build_checks(
    y_results: list[SimpleLinearRegressionYResult],
    params: SimpleLinearRegressionParams,
) -> list[AssumptionCheck]:
    return [
        check
        for yr in y_results
        for check in residual_assumption_checks(
            yr.title,
            yr.diagnostics.shapiro_wilk_p_value,
            yr.diagnostics.runs_p_value,
            params.alpha,
        )
    ]
