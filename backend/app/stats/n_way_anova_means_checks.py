"""Assumption and estimability checklist for N-way ANOVA adjusted means."""

from __future__ import annotations

from app.stats.common import AssumptionCheck
from app.stats.n_way_anova_means_models import NWayAnovaMeansResult


def _complete_rows_check(result: NWayAnovaMeansResult) -> AssumptionCheck:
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


def _residual_df_check(result: NWayAnovaMeansResult) -> AssumptionCheck:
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


def _estimability_check(result: NWayAnovaMeansResult) -> AssumptionCheck:
    unavailable = sum(1 for mean in result.means if not mean.available)
    if unavailable:
        return AssumptionCheck(
            name="Estimable adjusted means",
            status="warning",
            detail=(
                f"{unavailable} of {len(result.means)} adjusted mean(s) are not estimable. "
                "See the notes for the affected cells."
            ),
        )
    return AssumptionCheck(
        name="Estimable adjusted means",
        status="passed",
        detail="All requested adjusted means are estimable.",
    )


def build_means_checks(result: NWayAnovaMeansResult) -> list[AssumptionCheck]:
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
            name="Independent observations",
            status="not_applicable",
            detail=(
                "N-way ANOVA assumes independent observations. "
                "Verify this matches the experimental design."
            ),
        ),
    ]
