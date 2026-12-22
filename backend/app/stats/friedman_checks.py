"""Assumption checklist for Friedman's repeated-measures test."""

from __future__ import annotations

from app.stats.common import AssumptionCheck
from app.stats.friedman_models import FriedmanResult


def _numeric_check(result: FriedmanResult) -> AssumptionCheck:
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
            detail=(
                f"Non-numeric or non-finite cells were ignored in: {details}. "
                "Rows with such cells in any group were excluded."
            ),
        )
    return AssumptionCheck(
        name="Numeric data",
        status="passed",
        detail="Every non-empty cell in the selected groups was numeric and finite.",
    )


def _complete_blocks_check(result: FriedmanResult) -> AssumptionCheck:
    blocks = result.blocks
    if blocks.blocks_used < 2:
        return AssumptionCheck(
            name="Complete blocks",
            status="failed",
            detail=(
                f"Only {blocks.blocks_used} complete row(s) of {blocks.total_rows} were "
                "available. Friedman's test requires at least two complete rows."
            ),
        )
    if blocks.excluded_rows > 0:
        return AssumptionCheck(
            name="Complete blocks",
            status="warning",
            detail=(
                f"{blocks.excluded_rows} of {blocks.total_rows} rows were excluded "
                "because at least one group cell was missing or non-numeric "
                f"({blocks.excluded_missing_cells} missing and "
                f"{blocks.excluded_non_numeric_cells} non-numeric cell(s) in excluded "
                f"rows). {blocks.blocks_used} complete rows were used."
            ),
        )
    return AssumptionCheck(
        name="Complete blocks",
        status="passed",
        detail=f"All {blocks.blocks_used} rows were complete across the selected groups.",
    )


def _rank_variability_check(result: FriedmanResult) -> AssumptionCheck:
    if result.omnibus.available:
        return AssumptionCheck(
            name="Nonzero rank variability",
            status="passed",
            detail=(
                "The Friedman statistic is computable and the tie-correction "
                "denominator is positive."
            ),
        )
    note = result.omnibus.note or "The Friedman statistic is not computable."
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
            "Friedman's test is a rank-based test and does not require normality. "
            "It compares treatment ranks within each block and assumes the blocks "
            "come from the same population apart from treatment effects."
        ),
    )


def _approximation_check(result: FriedmanResult) -> AssumptionCheck:
    if not result.omnibus.available:
        note = result.omnibus.note or "The omnibus statistic is not available."
        return AssumptionCheck(
            name="Asymptotic chi-square approximation",
            status="warning",
            detail=f"The chi-square p-value is not available: {note}",
        )
    blocks_used = result.blocks.blocks_used
    if blocks_used < 5:
        return AssumptionCheck(
            name="Asymptotic chi-square approximation",
            status="warning",
            detail=(
                f"The p-value uses the asymptotic chi-square approximation with "
                f"df = {result.omnibus.df}, but only {blocks_used} complete block(s) "
                "were used. Interpret the p-value with caution."
            ),
        )
    return AssumptionCheck(
        name="Asymptotic chi-square approximation",
        status="passed",
        detail=(
            f"The p-value uses the chi-square approximation with df = "
            f"{result.omnibus.df}; {blocks_used} complete blocks were used."
        ),
    )


def _design_check(result: FriedmanResult) -> AssumptionCheck:
    two_group_note = (
        " With two groups, Friedman's test is equivalent to a sign test on the paired differences."
        if result.omnibus.num_groups == 2
        else ""
    )
    return AssumptionCheck(
        name="Independent blocks",
        status="not_applicable",
        detail=(
            "Friedman's test assumes that rows are independent blocks (for example, "
            "subjects) and ranks the treatments within each row. This cannot be tested "
            "automatically; verify it matches the experimental design. Each group must "
            f"be one column so rows pair across treatments.{two_group_note}"
        ),
    )


def build_checks(result: FriedmanResult) -> list[AssumptionCheck]:
    return [
        _numeric_check(result),
        _complete_blocks_check(result),
        _rank_variability_check(result),
        _distribution_check(),
        _approximation_check(result),
        _design_check(result),
    ]
