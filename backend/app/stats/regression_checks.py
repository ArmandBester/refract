"""Shared assumption checks for linear regression analyses."""

from __future__ import annotations

from app.stats.common import AssumptionCheck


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


def residual_assumption_checks(
    title: str,
    shapiro_p_value: float | None,
    runs_p_value: float | None,
    alpha: float,
) -> list[AssumptionCheck]:
    """Return the residual normality and independence checks for one response."""
    return [
        _assumption_check(
            f"{title}: residual normality",
            shapiro_p_value,
            alpha,
            test="Shapiro-Wilk",
            missing="Shapiro-Wilk is not available.",
            warning="Residuals deviate from normality",
            passed="No evidence of non-normal residuals",
        ),
        _assumption_check(
            f"{title}: residual independence",
            runs_p_value,
            alpha,
            test="runs test",
            missing="The runs test is not available.",
            warning="Residuals may not be independent",
            passed="No evidence of dependent residuals",
        ),
    ]


__all__ = ["residual_assumption_checks"]
