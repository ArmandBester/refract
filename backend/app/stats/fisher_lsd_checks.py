"""Assumption checklist for Fisher LSD post-hoc comparisons."""

from __future__ import annotations

from app.stats.common import AssumptionCheck
from app.stats.fisher_lsd_models import FisherLSDResult
from app.stats.posthoc import (
    independent_observations_check,
    normality_check,
    numeric_data_check,
    sample_size_check,
)


def _variability_check(result: FisherLSDResult) -> AssumptionCheck:
    unavailable = [comparison for comparison in result.comparisons if not comparison.available]
    if not unavailable:
        return AssumptionCheck(
            name="Nonzero pooled variance",
            status="passed",
            detail="The pooled within-group variance is positive.",
        )
    reasons: list[str] = []
    for comparison in unavailable:
        if comparison.note and comparison.note not in reasons:
            reasons.append(comparison.note)
    return AssumptionCheck(
        name="Nonzero pooled variance",
        status="warning",
        detail=(
            f"{len(unavailable)} comparison(s) could not be computed: "
            f"{'; '.join(reasons) or 'insufficient data'}."
        ),
    )


def _homogeneity_check(result: FisherLSDResult) -> AssumptionCheck:
    homogeneity = result.homogeneity
    if not homogeneity.available or homogeneity.p_value is None:
        return AssumptionCheck(
            name="Homogeneity of variance",
            status="not_applicable",
            detail="Bartlett's test is not available; Fisher LSD assumes equal variances.",
        )
    if homogeneity.p_value < result.params.alpha:
        return AssumptionCheck(
            name="Homogeneity of variance",
            status="warning",
            detail=(
                f"Bartlett's test rejected equal variances at alpha = "
                f"{result.params.alpha:g} (p = {homogeneity.p_value:.6g}). "
                "Fisher LSD may be unreliable; consider Tamhane T2 or Games-Howell."
            ),
        )
    return AssumptionCheck(
        name="Homogeneity of variance",
        status="passed",
        detail=(
            f"Bartlett's test did not reject equal variances at alpha = "
            f"{result.params.alpha:g} (p = {homogeneity.p_value:.6g})."
        ),
    )


def _adjustment_check(result: FisherLSDResult) -> AssumptionCheck:
    return AssumptionCheck(
        name="Multiple-comparison control",
        status="not_applicable",
        detail=(
            "Fisher LSD does not adjust p-values or confidence intervals for multiple "
            f"comparisons across the {len(result.comparisons)} pairwise comparison(s)."
        ),
    )


def build_checks(result: FisherLSDResult) -> list[AssumptionCheck]:
    return [
        numeric_data_check(result.group_summaries),
        sample_size_check(result.group_summaries, "Fisher LSD"),
        _variability_check(result),
        normality_check(result.group_summaries, result.params.alpha, "Fisher LSD"),
        _homogeneity_check(result),
        _adjustment_check(result),
        independent_observations_check("Fisher LSD"),
    ]
