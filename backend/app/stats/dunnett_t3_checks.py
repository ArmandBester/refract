"""Assumption checklist for Dunnett T3 post-hoc comparisons."""

from __future__ import annotations

from app.stats.common import AssumptionCheck, CheckStatus
from app.stats.dunnett_t3_models import DunnettT3Result


def _names(titles: list[str]) -> str:
    return ", ".join(f'"{title}"' for title in titles)


def _numeric_check(result: DunnettT3Result) -> AssumptionCheck:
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


def _sample_size_check(result: DunnettT3Result) -> AssumptionCheck:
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
            "Dunnett T3 requires at least 2 values in every group."
        ),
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


def _distribution_check(result: DunnettT3Result) -> AssumptionCheck:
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
                f"{_names(rejected)}. Dunnett T3 may be unreliable for those groups; "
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


def _design_check() -> AssumptionCheck:
    return AssumptionCheck(
        name="Independent observations",
        status="not_applicable",
        detail=(
            "Dunnett T3 assumes independent observations within and between groups. "
            "This cannot be tested automatically; verify it matches the experimental "
            "design."
        ),
    )


def build_checks(result: DunnettT3Result) -> list[AssumptionCheck]:
    return [
        _numeric_check(result),
        _sample_size_check(result),
        _variability_check(result),
        _distribution_check(result),
        _homogeneity_check(result),
        _adjustment_check(result),
        _design_check(),
    ]
