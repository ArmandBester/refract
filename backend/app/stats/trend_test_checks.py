"""Assumption checklist for the post-test for trend."""

from __future__ import annotations

from app.stats.common import AssumptionCheck
from app.stats.posthoc import (
    independent_observations_check,
    normality_check,
    numeric_data_check,
    sample_size_check,
)
from app.stats.trend_test_models import TrendTestResult


def _variability_check(result: TrendTestResult) -> AssumptionCheck:
    if result.anova.available:
        return AssumptionCheck(
            name="Nonzero variability",
            status="passed",
            detail="The pooled within-group mean square is positive.",
        )
    return AssumptionCheck(
        name="Nonzero variability",
        status="warning",
        detail=result.anova.note or "The trend test is not computable.",
    )


def _homogeneity_check(result: TrendTestResult) -> AssumptionCheck:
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
                f"{result.params.alpha} (p = {homogeneity.p_value:.6g}); the trend test "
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


def _trend_check(result: TrendTestResult) -> AssumptionCheck:
    return AssumptionCheck(
        name="Linear trend model",
        status="not_applicable",
        detail=(
            "The trend test assigns equally spaced scores 0, 1, ..., k - 1 to the "
            f"{len(result.groups)} groups in their resolved order and tests the "
            f"linear slope at confidence level {result.params.confidence_level:g} "
            f"and alpha = {result.params.alpha:g}. A deviation-from-linearity test "
            "is reported when at least 3 groups are available."
        ),
    )


def build_checks(result: TrendTestResult) -> list[AssumptionCheck]:
    return [
        numeric_data_check(result.group_summaries),
        sample_size_check(result.group_summaries, "Trend test"),
        _variability_check(result),
        normality_check(result.group_summaries, result.params.alpha, "Trend test"),
        _homogeneity_check(result),
        _trend_check(result),
        independent_observations_check("Trend test"),
    ]
