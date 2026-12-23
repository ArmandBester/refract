"""Assumption checks for nonlinear regression."""

from __future__ import annotations

from app.stats.common import AssumptionCheck
from app.stats.nonlinear_regression_models import (
    NonlinearRegressionParams,
    NonlinearRegressionYResult,
)
from app.stats.regression_checks import residual_assumption_checks


def build_checks(
    y_results: list[NonlinearRegressionYResult],
    params: NonlinearRegressionParams,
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


__all__ = ["build_checks"]
