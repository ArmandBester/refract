"""Assumption checklist for two-way ANOVA."""

from __future__ import annotations

from app.stats.common import AssumptionCheck
from app.stats.two_way_anova_models import TwoWayAnovaResult


def _numeric_check(result: TwoWayAnovaResult) -> AssumptionCheck:
    total = sum(cell.non_numeric for cell in result.cell_summaries)
    if total > 0:
        return AssumptionCheck(
            name="Numeric data",
            status="warning",
            detail=f"Non-numeric or non-finite cells were ignored ({total} total).",
        )
    return AssumptionCheck(
        name="Numeric data",
        status="passed",
        detail="All non-empty cells across the selected groups were numeric and finite.",
    )


def _residual_df_check(result: TwoWayAnovaResult) -> AssumptionCheck:
    residual = next((effect for effect in result.effects if effect.source == "Residual"), None)
    df = residual.df if residual is not None else None
    if df is None or df < 1:
        return AssumptionCheck(
            name="Residual degrees of freedom",
            status="failed",
            detail="The model has no residual degrees of freedom.",
        )
    return AssumptionCheck(
        name="Residual degrees of freedom",
        status="passed",
        detail=f"The model has {int(df)} residual degrees of freedom.",
    )


def _normality_check(result: TwoWayAnovaResult) -> AssumptionCheck:
    normality = result.residual_normality
    if not normality.available or normality.p_value is None:
        return AssumptionCheck(
            name="Approximately normal residuals",
            status="not_applicable",
            detail="No Shapiro-Wilk normality test was available for the residuals.",
        )
    if normality.p_value < result.params.alpha:
        return AssumptionCheck(
            name="Approximately normal residuals",
            status="warning",
            detail=(
                f"Shapiro-Wilk rejected normality at alpha = {result.params.alpha} "
                f"(p = {normality.p_value:.6g})."
            ),
        )
    return AssumptionCheck(
        name="Approximately normal residuals",
        status="passed",
        detail=(
            f"Shapiro-Wilk did not reject normality at alpha = {result.params.alpha} "
            f"(p = {normality.p_value:.6g})."
        ),
    )


def _homogeneity_check(result: TwoWayAnovaResult) -> AssumptionCheck:
    homogeneity = result.homogeneity
    if not homogeneity.available or homogeneity.p_value is None:
        return AssumptionCheck(
            name="Homogeneity of variance",
            status="not_applicable",
            detail=homogeneity.note or "Bartlett's test is not available for these data.",
        )
    if homogeneity.p_value < result.params.alpha:
        return AssumptionCheck(
            name="Homogeneity of variance",
            status="warning",
            detail=(
                f"Bartlett's test rejected equal variances at alpha = "
                f"{result.params.alpha} (p = {homogeneity.p_value:.6g})."
            ),
        )
    return AssumptionCheck(
        name="Homogeneity of variance",
        status="passed",
        detail=(
            f"Bartlett's test did not reject equal variances at alpha = "
            f"{result.params.alpha} (p = {homogeneity.p_value:.6g})."
        ),
    )


def build_checks(result: TwoWayAnovaResult) -> list[AssumptionCheck]:
    return [
        _numeric_check(result),
        AssumptionCheck(
            name="Factor levels",
            status="passed",
            detail="Both factors have at least two levels.",
        ),
        _residual_df_check(result),
        _normality_check(result),
        _homogeneity_check(result),
        AssumptionCheck(
            name="Independent observations",
            status="not_applicable",
            detail=(
                "Two-way ANOVA assumes independent observations. "
                "Verify this matches the experimental design."
            ),
        ),
    ]
