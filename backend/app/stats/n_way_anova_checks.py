"""Assumption checklist for N-way ANOVA."""

from __future__ import annotations

from app.stats.common import AssumptionCheck
from app.stats.n_way_anova_models import NWayAnovaResult


def _complete_rows_check(result: NWayAnovaResult) -> AssumptionCheck:
    if result.n_rows_excluded > 0:
        return AssumptionCheck(
            name="Complete observations",
            status="warning",
            detail=(
                f"{result.n_rows_used} row(s) used; {result.n_rows_excluded} row(s) "
                "excluded because the response or a factor value was missing, "
                "non-numeric, or non-finite."
            ),
        )
    return AssumptionCheck(
        name="Complete observations",
        status="passed",
        detail=(
            f"All {result.n_rows_used} row(s) have a numeric response and complete factor values."
        ),
    )


def _residual_df_check(result: NWayAnovaResult) -> AssumptionCheck:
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


def _normality_check(result: NWayAnovaResult) -> AssumptionCheck:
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


def _homogeneity_check(result: NWayAnovaResult) -> AssumptionCheck:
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


def build_checks(result: NWayAnovaResult) -> list[AssumptionCheck]:
    return [
        _complete_rows_check(result),
        AssumptionCheck(
            name="Factor levels",
            status="passed",
            detail=f"{len(result.factors)} factor(s) have at least two levels.",
        ),
        _residual_df_check(result),
        _normality_check(result),
        _homogeneity_check(result),
        AssumptionCheck(
            name="Independent observations",
            status="not_applicable",
            detail=(
                "N-way ANOVA assumes independent observations. "
                "Verify this matches the experimental design."
            ),
        ),
    ]
