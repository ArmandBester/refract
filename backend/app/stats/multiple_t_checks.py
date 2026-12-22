"""Assumption checklist for multiple t tests."""

from __future__ import annotations

from app.stats.common import AssumptionCheck, CheckStatus
from app.stats.multiple_t_models import MultipleTResult

_ADJUSTMENT_LABELS = {
    "benjamini_hochberg": "Benjamini-Hochberg",
    "benjamini_krieger_yekutieli": "Benjamini-Krieger-Yekutieli",
    "bonferroni": "Bonferroni",
}


def _names(titles: list[str]) -> str:
    return ", ".join(f'"{title}"' for title in titles)


def _numeric_check(result: MultipleTResult) -> AssumptionCheck:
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


def _sample_size_check(result: MultipleTResult) -> AssumptionCheck:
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
            "Comparisons involving these groups are unavailable."
        ),
    )


def _variability_check(result: MultipleTResult) -> AssumptionCheck:
    unavailable = [comparison for comparison in result.comparisons if not comparison.available]
    if not unavailable:
        return AssumptionCheck(
            name="Nonzero variability",
            status="passed",
            detail="Every comparison has a positive pooled standard error.",
        )
    reasons: list[str] = []
    for comparison in unavailable:
        if comparison.note and comparison.note not in reasons:
            reasons.append(comparison.note)
    return AssumptionCheck(
        name="Nonzero variability",
        status="warning",
        detail=(
            f"{len(unavailable)} comparison(s) could not be computed and were excluded "
            f"from the adjustment family: {'; '.join(reasons) or 'insufficient data'}."
        ),
    )


def _distribution_check(result: MultipleTResult) -> AssumptionCheck:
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
                f"{_names(rejected)}. The t tests may be unreliable for those groups; "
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


def _adjustment_check(result: MultipleTResult) -> AssumptionCheck:
    adjustment = result.adjustment
    excluded = adjustment.total_comparisons - adjustment.family_size
    return AssumptionCheck(
        name="Multiple-comparison control",
        status="not_applicable",
        detail=(
            f"Adjusted p-values use {_ADJUSTMENT_LABELS[adjustment.method]} across "
            f"{adjustment.family_size} defined comparison(s)"
            + (
                f"; {excluded} unavailable comparison(s) were excluded from the family"
                if excluded
                else ""
            )
            + ". Reported confidence intervals are unadjusted for multiple comparisons."
        ),
    )


def _design_check(result: MultipleTResult) -> AssumptionCheck:
    return AssumptionCheck(
        name="Independent observations",
        status="not_applicable",
        detail=(
            "Unpaired t tests assume observations are independent within and between "
            "groups. This cannot be tested automatically; verify it matches the "
            "experimental design."
        ),
    )


def build_checks(result: MultipleTResult) -> list[AssumptionCheck]:
    return [
        _numeric_check(result),
        _sample_size_check(result),
        _variability_check(result),
        _distribution_check(result),
        _adjustment_check(result),
        _design_check(result),
    ]
