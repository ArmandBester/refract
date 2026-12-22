"""Assumption checklist for Dunn post-hoc comparisons."""

from __future__ import annotations

from app.stats.common import AssumptionCheck
from app.stats.dunn_models import DunnPosthocResult
from app.stats.p_adjust import ADJUSTMENT_LABELS


def _numeric_check(result: DunnPosthocResult) -> AssumptionCheck:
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


def _sample_size_check(result: DunnPosthocResult) -> AssumptionCheck:
    empty = [group for group in result.group_summaries if group.n == 0]
    if empty:
        details = ", ".join(f'"{group.title}" (n = 0)' for group in empty)
        return AssumptionCheck(
            name="At least 1 numeric value per group",
            status="failed",
            detail=(
                f"Groups without numeric values: {details}. "
                "Every group requires at least one numeric value; comparisons involving "
                "an empty group are unavailable."
            ),
        )
    single = [group for group in result.group_summaries if group.n == 1]
    if single:
        details = ", ".join(f'"{group.title}" (n = 1)' for group in single)
        return AssumptionCheck(
            name="At least 1 numeric value per group",
            status="warning",
            detail=(
                f"Every group has at least one numeric value, but these groups contain "
                f"only one value: {details}. Their spread is unavailable and comparisons "
                "involving them rely on the asymptotic normal approximation."
            ),
        )
    return AssumptionCheck(
        name="At least 1 numeric value per group",
        status="passed",
        detail="Every group has at least one numeric value.",
    )


def _unavailable_reasons(result: DunnPosthocResult) -> list[str]:
    reasons: list[str] = []
    for comparison in result.comparisons:
        if not comparison.available and comparison.note and comparison.note not in reasons:
            reasons.append(comparison.note)
    return reasons


def _variability_check(result: DunnPosthocResult) -> AssumptionCheck:
    unavailable = [comparison for comparison in result.comparisons if not comparison.available]
    if not unavailable:
        return AssumptionCheck(
            name="Nonzero rank variability",
            status="passed",
            detail="Every comparison has a positive tie-corrected rank-variance standard error.",
        )
    reasons = _unavailable_reasons(result)
    return AssumptionCheck(
        name="Nonzero rank variability",
        status="warning",
        detail=(
            f"{len(unavailable)} comparison(s) could not be computed and were excluded "
            f"from the adjustment family: {'; '.join(reasons) or 'insufficient data'}."
        ),
    )


def _distribution_check() -> AssumptionCheck:
    return AssumptionCheck(
        name="Distribution shape",
        status="not_applicable",
        detail=(
            "Dunn's test is rank-based and does not require normality. It compares "
            "mean ranks, and interpreting it as a test of equal medians assumes "
            "similar distribution shapes across groups."
        ),
    )


def _approximation_check(result: DunnPosthocResult) -> AssumptionCheck:
    available = [comparison for comparison in result.comparisons if comparison.available]
    if not available:
        note = "; ".join(_unavailable_reasons(result)) or "insufficient data"
        return AssumptionCheck(
            name="Asymptotic normal approximation",
            status="warning",
            detail=f"The normal-approximation p-values are not available: {note}.",
        )
    small = [group for group in result.group_summaries if group.n < 5]
    if small:
        details = ", ".join(f'"{group.title}" (n = {group.n})' for group in small)
        return AssumptionCheck(
            name="Asymptotic normal approximation",
            status="warning",
            detail=(
                "The p-values use the asymptotic normal approximation. These groups "
                f"have fewer than 5 values: {details}; interpret the p-values with caution."
            ),
        )
    return AssumptionCheck(
        name="Asymptotic normal approximation",
        status="passed",
        detail=(
            "The p-values use the asymptotic normal approximation; every group has at "
            "least 5 values."
        ),
    )


def _adjustment_check(result: DunnPosthocResult) -> AssumptionCheck:
    adjustment = result.adjustment
    excluded = adjustment.total_comparisons - adjustment.family_size
    return AssumptionCheck(
        name="Multiple-comparison control",
        status="not_applicable",
        detail=(
            f"Adjusted p-values use {ADJUSTMENT_LABELS[adjustment.method]} across "
            f"{adjustment.family_size} defined comparison(s)"
            + (
                f"; {excluded} unavailable comparison(s) were excluded from the family"
                if excluded
                else ""
            )
            + ". Dunn comparisons are all pairwise; no confidence intervals are reported."
        ),
    )


def _design_check() -> AssumptionCheck:
    return AssumptionCheck(
        name="Independent observations",
        status="not_applicable",
        detail=(
            "Dunn's test assumes independent observations within and between groups. "
            "This cannot be tested automatically; verify it matches the experimental "
            "design. Repeated-measures designs require Friedman's test and paired "
            "follow-up comparisons."
        ),
    )


def build_checks(result: DunnPosthocResult) -> list[AssumptionCheck]:
    return [
        _numeric_check(result),
        _sample_size_check(result),
        _variability_check(result),
        _distribution_check(),
        _approximation_check(result),
        _adjustment_check(result),
        _design_check(),
    ]
