"""Assumption checklist for the random-intercept mixed model."""

from __future__ import annotations

from app.stats.common import AssumptionCheck
from app.stats.repeated_measures_mixed_model_models import RepeatedMeasuresMixedModelResult


def _numeric_check(result: RepeatedMeasuresMixedModelResult) -> AssumptionCheck:
    if result.rows.non_numeric_cells > 0:
        return AssumptionCheck(
            name="Numeric data",
            status="warning",
            detail=(
                f"{result.rows.non_numeric_cells} non-numeric or non-finite cell(s) were ignored."
            ),
        )
    return AssumptionCheck(
        name="Numeric data",
        status="passed",
        detail="All retained cells are numeric and finite.",
    )


def _missing_check(result: RepeatedMeasuresMixedModelResult) -> AssumptionCheck:
    if result.rows.missing_cells > 0:
        return AssumptionCheck(
            name="Missing values",
            status="warning",
            detail=(
                f"{result.rows.missing_cells} missing cell(s) were handled by the "
                "mixed model using the available observations."
            ),
        )
    return AssumptionCheck(
        name="Missing values",
        status="passed",
        detail="No missing cells; the mixed model agrees with the complete-data analysis.",
    )


def _observations_check(result: RepeatedMeasuresMixedModelResult) -> AssumptionCheck:
    if result.rows.observations < result.rows.conditions + 1:
        return AssumptionCheck(
            name="Sufficient observations",
            status="failed",
            detail="Too few observed cells to fit the mixed model.",
        )
    return AssumptionCheck(
        name="Sufficient observations",
        status="passed",
        detail=(
            f"{result.rows.observations} observed cell(s) across {result.rows.subjects} subject(s)."
        ),
    )


def _convergence_check(result: RepeatedMeasuresMixedModelResult) -> AssumptionCheck:
    if not result.likelihood_ratio.available:
        return AssumptionCheck(
            name="Model convergence",
            status="failed",
            detail="The mixed model did not converge.",
        )
    return AssumptionCheck(
        name="Model convergence",
        status="passed",
        detail="The random-intercept mixed model converged.",
    )


def _random_effect_check(result: RepeatedMeasuresMixedModelResult) -> AssumptionCheck:
    if result.subject_variance is None or result.subject_variance <= 0.0:
        return AssumptionCheck(
            name="Random intercept",
            status="warning",
            detail="The estimated subject random-intercept variance is zero or unavailable.",
        )
    return AssumptionCheck(
        name="Random intercept",
        status="passed",
        detail="A positive subject random-intercept variance was estimated.",
    )


def _diagnostics_check(result: RepeatedMeasuresMixedModelResult) -> AssumptionCheck:
    flagged = [item.subject for item in result.influence if item.flagged]
    if flagged:
        return AssumptionCheck(
            name="Influence checks",
            status="warning",
            detail=(
                "Subject(s) " + ", ".join(str(item) for item in flagged) + " may strongly "
                "influence the fit; review the residual plot and data."
            ),
        )
    return AssumptionCheck(
        name="Influence checks",
        status="passed",
        detail="No subject exceeded the influence thresholds.",
    )


def _design_check(result: RepeatedMeasuresMixedModelResult) -> AssumptionCheck:
    return AssumptionCheck(
        name="Independent subjects",
        status="not_applicable",
        detail=(
            "Rows must be independent subjects or matched blocks; this cannot "
            "be verified automatically."
        ),
    )


def build_checks(result: RepeatedMeasuresMixedModelResult) -> list[AssumptionCheck]:
    return [
        _numeric_check(result),
        _missing_check(result),
        _observations_check(result),
        _convergence_check(result),
        _random_effect_check(result),
        _diagnostics_check(result),
        _design_check(result),
    ]
