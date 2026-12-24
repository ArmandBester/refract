"""Assumption checks for multiple linear regression."""

from __future__ import annotations

from app.stats.common import AssumptionCheck
from app.stats.multiple_linear_regression_fit import VIF_THRESHOLD
from app.stats.multiple_linear_regression_models import (
    MultipleLinearRegressionParams,
    MultipleLinearRegressionYResult,
)
from app.stats.regression_checks import residual_assumption_checks


def _collinearity_check(yr: MultipleLinearRegressionYResult) -> AssumptionCheck:
    name = f"{yr.title}: predictor collinearity"
    regression = yr.regression
    if not regression.available:
        return AssumptionCheck(
            name=name,
            status="not_applicable",
            detail=regression.note or "The fit is not available.",
        )
    threshold = regression.vif_threshold or VIF_THRESHOLD
    vif_entries = [
        (coefficient.term, coefficient.vif)
        for coefficient in regression.coefficients[1:]
        if coefficient.vif is not None
    ]
    high = [(term, vif) for term, vif in vif_entries if vif > threshold]
    if high:
        listed = ", ".join(f"{term} = {vif:.4g}" for term, vif in high)
        return AssumptionCheck(
            name=name,
            status="warning",
            detail=f"Predictor VIF exceeds {threshold:g} for {listed}.",
        )
    max_vif = max(vif for _, vif in vif_entries)
    return AssumptionCheck(
        name=name,
        status="passed",
        detail=f"No predictor VIF exceeds {threshold:g} (max VIF = {max_vif:.4g}).",
    )


def build_checks(
    y_results: list[MultipleLinearRegressionYResult],
    params: MultipleLinearRegressionParams,
) -> list[AssumptionCheck]:
    return [
        check
        for yr in y_results
        for check in [
            *residual_assumption_checks(
                yr.title,
                yr.diagnostics.shapiro_wilk_p_value,
                yr.diagnostics.runs_p_value,
                params.alpha,
            ),
            _collinearity_check(yr),
        ]
    ]


__all__ = ["build_checks"]
