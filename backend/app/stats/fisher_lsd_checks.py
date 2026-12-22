"""Assumption checklist for Fisher LSD post-hoc comparisons."""

from __future__ import annotations

from app.stats.common import AssumptionCheck, CheckStatus
from app.stats.fisher_lsd_models import FisherLSDResult


def _names(titles: list[str]) -> str:
    return ", ".join(f'"{title}"' for title in titles)


def _numeric_check(result: FisherLSDResult) -> AssumptionCheck:
    total = sum(group.non_numeric for group in result.group_summaries)
    if total > 0:
        details = ", ".join(
            f'"{group.title}" ({group.non_numeric})'
            for group in result.group_summaries
            if group.non_numeric
        )
        return AssumptionCheck(
            name="Numeric data",
            status="warning",
            detail=f"Non-numeric or non-finite cells were ignored in: {details}.",
        )
    return AssumptionCheck(
        name="Numeric data",
        status="passed",
        detail="All non-empty cells across the selected groups were numeric and finite.",
    )


def _sample_size_check(result: FisherLSDResult) -> AssumptionCheck:
    small = [group for group in result.group_summaries if group.n < 2]
    if not small:
        return AssumptionCheck(
            name="At least 2 numeric values per group",
            status="passed",
            detail="Every group has at least 2 numeric values.",
        )
    zero = [group for group in small if group.n == 0]
    status: CheckStatus = "failed" if zero else "warning"
    details = ", ".join(f'"{group.title}" (n = {group.n})' for group in small)
    return AssumptionCheck(
        name="At least 2 numeric values per group",
        status=status,
        detail=(
            f"Groups with fewer than 2 numeric values: {details}. "
            "Fisher LSD requires at least 2 values in every group."
        ),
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


def _distribution_check(result: FisherLSDResult) -> AssumptionCheck:
    alpha = result.params.alpha
    available = [group for group in result.group_summaries if group.normality.available]
    if not available:
        return AssumptionCheck(
            name="Approximately normal data",
            status="not_applicable",
            detail="No Shapiro-Wilk normality test was available for any group.",
        )
    rejected = [
        group.title
        for group in available
        if group.normality.p_value is not None and group.normality.p_value < alpha
    ]
    if rejected:
        return AssumptionCheck(
            name="Approximately normal data",
            status="warning",
            detail=(
                f"Shapiro-Wilk rejected normality at alpha = {alpha} for: "
                f"{_names(rejected)}. Fisher LSD may be unreliable for those groups; "
                "consider a rank-based approach."
            ),
        )
    return AssumptionCheck(
        name="Approximately normal data",
        status="passed",
        detail=(
            f"No Shapiro-Wilk rejection at alpha = {alpha} among the "
            f"{len(available)} group(s) where normality could be tested."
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


def _design_check() -> AssumptionCheck:
    return AssumptionCheck(
        name="Independent observations",
        status="not_applicable",
        detail=(
            "Fisher LSD assumes independent observations within and between groups. "
            "This cannot be tested automatically; verify it matches the experimental "
            "design."
        ),
    )


def build_checks(result: FisherLSDResult) -> list[AssumptionCheck]:
    return [
        _numeric_check(result),
        _sample_size_check(result),
        _variability_check(result),
        _distribution_check(result),
        _homogeneity_check(result),
        _adjustment_check(result),
        _design_check(),
    ]
