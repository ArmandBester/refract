"""Assumption checklist for repeated-measures pairwise post-hoc tests."""

from __future__ import annotations

from app.stats.common import AssumptionCheck
from app.stats.repeated_measures_posthoc_models import RepeatedMeasuresPosthocResult


def _numeric_check(result: RepeatedMeasuresPosthocResult) -> AssumptionCheck:
    affected = [group for group in result.group_summaries if group.non_numeric]
    if affected:
        details = ", ".join(f'"{group.title}" ({group.non_numeric})' for group in affected)
        return AssumptionCheck(
            name="Numeric data",
            status="warning",
            detail=f"Non-numeric or non-finite cells were ignored in: {details}.",
        )
    return AssumptionCheck(
        name="Numeric data",
        status="passed",
        detail="All non-empty cells across the selected conditions were numeric and finite.",
    )


def _pairs_check(result: RepeatedMeasuresPosthocResult) -> AssumptionCheck:
    unavailable = [comparison for comparison in result.comparisons if not comparison.available]
    if not unavailable:
        return AssumptionCheck(
            name="Complete pairs",
            status="passed",
            detail="Every comparison had at least two complete subject pairs.",
        )
    notes = sorted({comparison.note for comparison in unavailable if comparison.note})
    detail = (
        f"{len(unavailable)} of {len(result.comparisons)} comparison(s) were unavailable: "
        + "; ".join(notes)
        if notes
        else f"{len(unavailable)} of {len(result.comparisons)} comparison(s) were unavailable."
    )
    return AssumptionCheck(
        name="Complete pairs",
        status="warning",
        detail=detail,
    )


def _normality_check(result: RepeatedMeasuresPosthocResult) -> AssumptionCheck:
    available = [group for group in result.group_summaries if group.normality.available]
    if not available:
        return AssumptionCheck(
            name="Approximately normal data",
            status="not_applicable",
            detail="No Shapiro-Wilk normality test was available for any condition.",
        )
    rejected = [
        group.title
        for group in available
        if group.normality.p_value is not None and group.normality.p_value < result.params.alpha
    ]
    if rejected:
        names = ", ".join(f'"{title}"' for title in rejected)
        return AssumptionCheck(
            name="Approximately normal data",
            status="warning",
            detail=(
                f"Shapiro-Wilk rejected normality at alpha = {result.params.alpha} for: "
                f"{names}. The paired t tests may be unreliable; consider a rank-based "
                "approach."
            ),
        )
    return AssumptionCheck(
        name="Approximately normal data",
        status="passed",
        detail=(
            f"No Shapiro-Wilk rejection at alpha = {result.params.alpha} among the "
            f"{len(available)} condition(s) where normality could be tested."
        ),
    )


def _adjustment_check(result: RepeatedMeasuresPosthocResult) -> AssumptionCheck:
    adjustment = result.adjustment
    return AssumptionCheck(
        name="Multiple-comparison control",
        status="passed",
        detail=(
            f"Adjusted p-values use {result.params.adjustment} over "
            f"{adjustment.family_size} available comparison(s) of "
            f"{adjustment.total_comparisons} total. Confidence intervals are "
            "unadjusted per-comparison intervals."
        ),
    )


def _design_check() -> AssumptionCheck:
    return AssumptionCheck(
        name="Independent subjects",
        status="not_applicable",
        detail=(
            "Repeated-measures post-hoc tests assume one measurement per condition for "
            "each subject and independent subjects. This cannot be tested automatically; "
            "verify it matches the experimental design. Each condition must be one column."
        ),
    )


def build_checks(result: RepeatedMeasuresPosthocResult) -> list[AssumptionCheck]:
    return [
        _numeric_check(result),
        _pairs_check(result),
        _normality_check(result),
        _adjustment_check(result),
        _design_check(),
    ]
