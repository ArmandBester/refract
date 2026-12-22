"""Assumption checklist for Dunnett T3 post-hoc comparisons."""

from __future__ import annotations

from app.stats.common import AssumptionCheck
from app.stats.dunnett_t3_models import DunnettT3Result
from app.stats.posthoc import (
    independent_observations_check,
    normality_check,
    numeric_data_check,
    sample_size_check,
)


def _variability_check(result: DunnettT3Result) -> AssumptionCheck:
    unavailable = [comparison for comparison in result.comparisons if not comparison.available]
    if not unavailable:
        return AssumptionCheck(
            name="Nonzero variance in each comparison",
            status="passed",
            detail=(
                "Every pairwise comparison has a positive standard error and a positive "
                "Welch-Satterthwaite degrees of freedom."
            ),
        )
    reasons: list[str] = []
    for comparison in unavailable:
        if comparison.note and comparison.note not in reasons:
            reasons.append(comparison.note)
    return AssumptionCheck(
        name="Nonzero variance in each comparison",
        status="warning",
        detail=(
            f"{len(unavailable)} comparison(s) could not be computed: "
            f"{'; '.join(reasons) or 'insufficient data'}."
        ),
    )


def _homogeneity_check(result: DunnettT3Result) -> AssumptionCheck:
    homogeneity = result.homogeneity
    reference = ""
    if homogeneity.available and homogeneity.p_value is not None:
        reference = f" Bartlett's test p = {homogeneity.p_value:.6g} is reported for reference."
    return AssumptionCheck(
        name="Homogeneity of variance",
        status="not_applicable",
        detail="Dunnett T3 does not assume equal variances." + reference,
    )


def _adjustment_check(result: DunnettT3Result) -> AssumptionCheck:
    return AssumptionCheck(
        name="Multiple-comparison control",
        status="not_applicable",
        detail=(
            "Dunnett T3 p-values and pairwise confidence intervals control the "
            f"family-wise error rate across all {len(result.comparisons)} pairwise "
            f"comparison(s) using the studentized maximum modulus distribution at "
            f"confidence level {result.params.confidence_level:g} and "
            f"alpha = {result.params.alpha:g}."
        ),
    )


def build_checks(result: DunnettT3Result) -> list[AssumptionCheck]:
    return [
        numeric_data_check(result.group_summaries),
        sample_size_check(result.group_summaries, "Dunnett T3"),
        _variability_check(result),
        normality_check(result.group_summaries, result.params.alpha, "Dunnett T3"),
        _homogeneity_check(result),
        _adjustment_check(result),
        independent_observations_check("Dunnett T3"),
    ]
