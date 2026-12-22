"""Assumption checklist for one-way ANOVA."""

from __future__ import annotations

from app.stats.common import AssumptionCheck, CheckStatus
from app.stats.one_way_anova_models import OneWayAnovaResult


def _names(titles: list[str]) -> str:
    return ", ".join(f'"{title}"' for title in titles)


def _numeric_check(result: OneWayAnovaResult) -> AssumptionCheck:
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


def _sample_size_check(result: OneWayAnovaResult) -> AssumptionCheck:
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
            "One-way ANOVA requires at least 2 values in every group."
        ),
    )


def _variability_check(result: OneWayAnovaResult) -> AssumptionCheck:
    if result.omnibus.available:
        if result.params.test == "welch":
            detail = "Every group has nonzero variance and the ANOVA denominator is positive."
        elif result.params.test == "brown_forsythe":
            detail = "The Brown-Forsythe denominator is positive."
        else:
            detail = "The within-group mean square is positive."
        return AssumptionCheck(
            name="Nonzero variability",
            status="passed",
            detail=detail,
        )
    note = result.omnibus.note or "The ANOVA statistic is not computable."
    return AssumptionCheck(
        name="Nonzero variability",
        status="warning",
        detail=note,
    )


def _distribution_check(result: OneWayAnovaResult) -> AssumptionCheck:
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
                f"{_names(rejected)}. ANOVA may be unreliable for those groups; "
                "consider a rank-based or distribution-free approach."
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


def _homogeneity_check(result: OneWayAnovaResult) -> AssumptionCheck:
    homogeneity = result.homogeneity
    if result.params.test in {"welch", "brown_forsythe"}:
        reference = (
            f" Bartlett's test p = {homogeneity.p_value:.6g} is reported for reference."
            if homogeneity.available and homogeneity.p_value is not None
            else ""
        )
        label = "Welch ANOVA" if result.params.test == "welch" else "Brown-Forsythe ANOVA"
        return AssumptionCheck(
            name="Homogeneity of variance",
            status="not_applicable",
            detail=(f"{label} does not assume equal variances." + reference),
        )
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
                f"{result.params.alpha} (p = {homogeneity.p_value:.6g}); "
                "consider Welch ANOVA."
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


def _design_check(result: OneWayAnovaResult) -> AssumptionCheck:
    return AssumptionCheck(
        name="Independent observations",
        status="not_applicable",
        detail=(
            "One-way ANOVA assumes independent observations within and between "
            "groups. This cannot be tested automatically; verify it matches the "
            "experimental design."
        ),
    )


def build_checks(result: OneWayAnovaResult) -> list[AssumptionCheck]:
    return [
        _numeric_check(result),
        _sample_size_check(result),
        _variability_check(result),
        _distribution_check(result),
        _homogeneity_check(result),
        _design_check(result),
    ]
