"""Assumption checklist for principal component analysis."""

from __future__ import annotations

from app.stats.common import AssumptionCheck, CheckStatus
from app.stats.pca_models import PcaResult


def build_pca_checks(result: PcaResult) -> list[AssumptionCheck]:
    checks: list[AssumptionCheck] = []
    complete_status: CheckStatus = "passed"
    if result.n_rows_excluded > 0:
        complete_status = "warning"
    if result.n_rows_used < 2:
        complete_status = "failed"
    checks.append(
        AssumptionCheck(
            name="Complete observations",
            status=complete_status,
            detail=(
                f"{result.n_rows_used} complete row(s) used; {result.n_rows_excluded} row(s) "
                "excluded because a selected value was blank or non-numeric."
            ),
        )
    )

    variance_status: CheckStatus
    if not result.available:
        if result.n_rows_used < 2:
            variance_status = "not_applicable"
            variance_detail = (
                "At least two complete rows are needed before variance can be checked."
            )
        else:
            variance_status = "failed"
            variance_detail = result.note or "One or more selected columns have zero variance."
    else:
        variance_status = "passed"
        variance_detail = "Every selected column has nonzero variance."
    checks.append(
        AssumptionCheck(
            name="Nonzero variance",
            status=variance_status,
            detail=variance_detail,
        )
    )

    selected_count = len(result.column_indices)
    sample_status: CheckStatus = "passed"
    sample_detail = f"{result.n_rows_used} complete row(s) for {selected_count} selected column(s)."
    if result.n_rows_used < 2:
        sample_status = "failed"
    elif result.n_rows_used <= selected_count:
        sample_status = "warning"
        sample_detail += " More rows than columns are recommended for stable component scores."
    checks.append(
        AssumptionCheck(
            name="Sample size",
            status=sample_status,
            detail=sample_detail,
        )
    )

    rank_status: CheckStatus
    if not result.available:
        rank_status = "not_applicable"
        rank_detail = "Correlation rank is checked after PCA is computed."
    elif result.available_components < selected_count:
        rank_status = "warning"
        rank_detail = (
            f"Selected columns are linearly dependent; {result.available_components} of "
            f"{selected_count} components have positive variance."
        )
    else:
        rank_status = "passed"
        rank_detail = f"All {selected_count} components have positive variance."
    checks.append(
        AssumptionCheck(
            name="Correlation rank",
            status=rank_status,
            detail=rank_detail,
        )
    )
    return checks


__all__ = ["build_pca_checks"]
