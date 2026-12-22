"""Assumption checklist for Nemenyi comparisons."""

from __future__ import annotations

from app.stats.common import AssumptionCheck
from app.stats.nemenyi_models import NemenyiResult


def _numeric_check(result: NemenyiResult) -> AssumptionCheck:
    affected = [group.title for group in result.group_summaries if group.non_numeric > 0]
    if affected:
        return AssumptionCheck(
            name="Numeric data",
            status="warning",
            detail=("Non-numeric or non-finite cells were ignored in " + ", ".join(affected) + "."),
        )
    return AssumptionCheck(
        name="Numeric data",
        status="passed",
        detail="Every non-empty cell in the selected groups was numeric and finite.",
    )


def _complete_blocks_check(result: NemenyiResult) -> AssumptionCheck:
    if result.blocks.blocks_used < 2:
        return AssumptionCheck(
            name="Complete blocks",
            status="failed",
            detail="At least two complete blocks are required for Nemenyi comparisons.",
        )
    if result.blocks.excluded_rows > 0:
        return AssumptionCheck(
            name="Complete blocks",
            status="warning",
            detail=(
                f"{result.blocks.blocks_used} of {result.blocks.total_rows} rows were complete; "
                f"{result.blocks.excluded_rows} row(s) were excluded listwise."
            ),
        )
    return AssumptionCheck(
        name="Complete blocks",
        status="passed",
        detail=f"All {result.blocks.blocks_used} rows were complete across the selected groups.",
    )


def _variability_check(result: NemenyiResult) -> AssumptionCheck:
    available = [comparison for comparison in result.comparisons if comparison.available]
    if not available:
        return AssumptionCheck(
            name="Nonzero rank variability",
            status="warning",
            detail="No Nemenyi comparison was computable for these data.",
        )
    return AssumptionCheck(
        name="Nonzero rank variability",
        status="passed",
        detail="Nemenyi comparisons were computable for the selected groups.",
    )


def _studentized_range_check(result: NemenyiResult) -> AssumptionCheck:
    if result.blocks.blocks_used < 5 or result.ties_present:
        return AssumptionCheck(
            name="Studentized range approximation",
            status="warning",
            detail=(
                "Nemenyi p-values use the studentized range distribution with "
                "infinite degrees of freedom; small samples or ties make the "
                "approximation less exact."
            ),
        )
    return AssumptionCheck(
        name="Studentized range approximation",
        status="passed",
        detail=(
            "Nemenyi p-values use the studentized range distribution "
            "with infinite degrees of freedom."
        ),
    )


def build_checks(result: NemenyiResult) -> list[AssumptionCheck]:
    return [
        _numeric_check(result),
        _complete_blocks_check(result),
        _variability_check(result),
        AssumptionCheck(
            name="Distribution shape",
            status="not_applicable",
            detail="Nemenyi comparisons are rank-based and do not require normality.",
        ),
        _studentized_range_check(result),
        AssumptionCheck(
            name="Independent blocks",
            status="not_applicable",
            detail="Rows must be independent blocks; treatments are compared within each row.",
        ),
    ]
