"""Assumption checklist for Newman-Keuls post-hoc comparisons."""

from __future__ import annotations

from app.stats.common import AssumptionCheck
from app.stats.newman_keuls_models import NewmanKeulsResult
from app.stats.posthoc import (
    independent_observations_check,
    normality_check,
    numeric_data_check,
    sample_size_check,
)


def _variability_check(result: NewmanKeulsResult) -> AssumptionCheck:
    if result.anova.available:
        return AssumptionCheck(
            name="Nonzero variability",
            status="passed",
            detail="The pooled within-group mean square is positive.",
        )
    return AssumptionCheck(
        name="Nonzero variability",
        status="warning",
        detail=result.anova.note or "Newman-Keuls is not computable.",
    )


def _homogeneity_check(result: NewmanKeulsResult) -> AssumptionCheck:
    homogeneity = result.homogeneity
    if not homogeneity.available:
        return AssumptionCheck(
            name="Homogeneity of variance",
            status="not_applicable",
            detail=homogeneity.note or "Bartlett's test is not available for these data.",
        )
    assert homogeneity.p_value is not None
    if homogeneity.p_value < result.params.alpha:
        return AssumptionCheck(
            name="Homogeneity of variance",
            status="warning",
            detail=(
                f"Bartlett's test rejected equal variances at alpha = "
                f"{result.params.alpha} (p = {homogeneity.p_value:.6g}); Newman-Keuls "
                "assumes equal variances. Consider Welch ANOVA and Games-Howell "
                "post-hoc comparisons."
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


def _adjustment_check(result: NewmanKeulsResult) -> AssumptionCheck:
    return AssumptionCheck(
        name="Multiple-comparison control",
        status="not_applicable",
        detail=(
            "Newman-Keuls p-values and simultaneous confidence intervals control the "
            f"family-wise error rate across all {len(result.comparisons)} pairwise "
            f"comparison(s) at confidence level {result.params.confidence_level:g} "
            f"and alpha = {result.params.alpha:g}."
        ),
    )


def build_checks(result: NewmanKeulsResult) -> list[AssumptionCheck]:
    return [
        numeric_data_check(result.group_summaries),
        sample_size_check(result.group_summaries, "Newman-Keuls"),
        _variability_check(result),
        normality_check(result.group_summaries, result.params.alpha, "Newman-Keuls"),
        _homogeneity_check(result),
        _adjustment_check(result),
        independent_observations_check("Newman-Keuls"),
    ]
