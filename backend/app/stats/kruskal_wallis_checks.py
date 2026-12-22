"""Assumption checklist for the Kruskal-Wallis omnibus test."""

from __future__ import annotations

from app.stats.common import AssumptionCheck, CheckStatus
from app.stats.kruskal_wallis_models import KruskalWallisResult


def _numeric_check(result: KruskalWallisResult) -> AssumptionCheck:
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


def _sample_size_check(result: KruskalWallisResult) -> AssumptionCheck:
    empty = [group for group in result.group_summaries if group.n == 0]
    if empty:
        status: CheckStatus = "failed"
        details = ", ".join(f'"{group.title}" (n = 0)' for group in empty)
        return AssumptionCheck(
            name="At least 1 numeric value per group",
            status=status,
            detail=(
                f"Groups without numeric values: {details}. "
                "Every group requires at least one numeric value."
            ),
        )
    single = [group for group in result.group_summaries if group.n == 1]
    if single:
        details = ", ".join(f'"{group.title}" (n = 1)' for group in single)
        return AssumptionCheck(
            name="At least 1 numeric value per group",
            status="warning",
            detail=(
                f"Every group has at least one numeric value, but these groups "
                f"contain only one value: {details}. Group summaries of spread "
                "are unavailable for them."
            ),
        )
    return AssumptionCheck(
        name="At least 1 numeric value per group",
        status="passed",
        detail="Every group has at least one numeric value.",
    )


def _rank_variability_check(result: KruskalWallisResult) -> AssumptionCheck:
    if result.omnibus.available:
        return AssumptionCheck(
            name="Nonzero rank variability",
            status="passed",
            detail=(
                "The Kruskal-Wallis statistic is computable and the tie correction "
                "denominator is positive."
            ),
        )
    note = result.omnibus.note or "The Kruskal-Wallis statistic is not computable."
    return AssumptionCheck(
        name="Nonzero rank variability",
        status="warning",
        detail=note,
    )


def _distribution_check() -> AssumptionCheck:
    return AssumptionCheck(
        name="Distribution shape",
        status="not_applicable",
        detail=(
            "Kruskal-Wallis is a rank-based test and does not require normality. "
            "Distribution shape still matters for interpretation: the test compares "
            "rank distributions and assumes similar distribution shapes across groups "
            "when interpreted as a test of equal medians."
        ),
    )


def _approximation_check(result: KruskalWallisResult) -> AssumptionCheck:
    if not result.omnibus.available:
        note = result.omnibus.note or "The omnibus statistic is not available."
        return AssumptionCheck(
            name="Asymptotic chi-square approximation",
            status="warning",
            detail=f"The chi-square p-value is not available: {note}",
        )
    small = [group for group in result.group_summaries if group.n < 5]
    if small:
        details = ", ".join(f'"{group.title}" (n = {group.n})' for group in small)
        return AssumptionCheck(
            name="Asymptotic chi-square approximation",
            status="warning",
            detail=(
                f"The p-value uses the asymptotic chi-square approximation with "
                f"df = {result.omnibus.df}. These groups have fewer than 5 values: "
                f"{details}; interpret the p-value with caution."
            ),
        )
    return AssumptionCheck(
        name="Asymptotic chi-square approximation",
        status="passed",
        detail=(
            f"The p-value uses the chi-square approximation with df = "
            f"{result.omnibus.df}; every group has at least 5 values."
        ),
    )


def _design_check() -> AssumptionCheck:
    return AssumptionCheck(
        name="Independent observations",
        status="not_applicable",
        detail=(
            "Kruskal-Wallis assumes independent observations within and between "
            "groups. This cannot be tested automatically; verify it matches the "
            "experimental design. Repeated-measures designs require Friedman's test."
        ),
    )


def build_checks(result: KruskalWallisResult) -> list[AssumptionCheck]:
    return [
        _numeric_check(result),
        _sample_size_check(result),
        _rank_variability_check(result),
        _distribution_check(),
        _approximation_check(result),
        _design_check(),
    ]
