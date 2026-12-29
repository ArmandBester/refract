"""Assumption and estimability checklist for N-way ANOVA comparisons."""

from __future__ import annotations

from app.stats.common import AssumptionCheck
from app.stats.n_way_anova_comparisons_models import NWayAnovaComparisonsResult


def _complete_rows_check(result: NWayAnovaComparisonsResult) -> AssumptionCheck:
    if result.n_rows_excluded > 0:
        return AssumptionCheck(
            name="Complete observations",
            status="warning",
            detail=(
                f"{result.n_rows_used} row(s) used; {result.n_rows_excluded} row(s) "
                "excluded because the response or a factor value was missing, "
                "non-numeric, or non-finite."
            ),
        )
    return AssumptionCheck(
        name="Complete observations",
        status="passed",
        detail=(
            f"All {result.n_rows_used} row(s) have a numeric response and complete factor values."
        ),
    )


def _residual_df_check(result: NWayAnovaComparisonsResult) -> AssumptionCheck:
    if result.residual_df < 1:
        return AssumptionCheck(
            name="Residual degrees of freedom",
            status="failed",
            detail="The model has no residual degrees of freedom.",
        )
    return AssumptionCheck(
        name="Residual degrees of freedom",
        status="passed",
        detail=f"The model has {int(result.residual_df)} residual degrees of freedom.",
    )


def _estimability_check(result: NWayAnovaComparisonsResult) -> AssumptionCheck:
    unavailable = result.adjustment.unavailable_comparisons
    if unavailable:
        return AssumptionCheck(
            name="Estimable comparisons",
            status="warning",
            detail=(
                f"{unavailable} of {result.adjustment.total_comparisons} comparison(s) "
                "are not estimable. See the notes for the affected comparisons."
            ),
        )
    return AssumptionCheck(
        name="Estimable comparisons",
        status="passed",
        detail="All requested comparisons are estimable.",
    )


def build_comparisons_checks(result: NWayAnovaComparisonsResult) -> list[AssumptionCheck]:
    return [
        _complete_rows_check(result),
        AssumptionCheck(
            name="Factor levels",
            status="passed",
            detail=f"{len(result.factors)} factor(s) have at least two levels.",
        ),
        _residual_df_check(result),
        _estimability_check(result),
        AssumptionCheck(
            name="Multiple-comparison adjustment",
            status="passed",
            detail=(
                f"{result.adjustment.method.title()} adjusted p-values use each by group as "
                "a separate family over available comparisons. Confidence intervals are "
                "plain and are not adjusted for multiple comparisons."
            ),
        ),
        AssumptionCheck(
            name="Independent observations",
            status="not_applicable",
            detail=(
                "N-way ANOVA assumes independent observations. "
                "Verify this matches the experimental design."
            ),
        ),
    ]
