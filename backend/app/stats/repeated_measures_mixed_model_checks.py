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


def _residual_normality_check(result: RepeatedMeasuresMixedModelResult) -> AssumptionCheck:
    normality = result.residual_normality
    if not normality.available or normality.p_value is None:
        return AssumptionCheck(
            name="Residual normality",
            status="not_applicable",
            detail=normality.note or "Shapiro-Wilk is not available for these residuals.",
        )
    if normality.p_value < result.params.alpha:
        return AssumptionCheck(
            name="Residual normality",
            status="warning",
            detail=(
                f"Shapiro-Wilk rejected normal residuals at alpha = "
                f"{result.params.alpha} (p = {normality.p_value:.6g})."
            ),
        )
    return AssumptionCheck(
        name="Residual normality",
        status="passed",
        detail=(
            f"Shapiro-Wilk did not reject normal residuals at alpha = "
            f"{result.params.alpha} (p = {normality.p_value:.6g})."
        ),
    )


def _residual_homogeneity_check(result: RepeatedMeasuresMixedModelResult) -> AssumptionCheck:
    homogeneity = result.residual_homogeneity
    if not homogeneity.available or homogeneity.p_value is None:
        return AssumptionCheck(
            name="Residual variance by condition",
            status="not_applicable",
            detail=homogeneity.note or "Bartlett's test is not available for these residuals.",
        )
    if homogeneity.p_value < result.params.alpha:
        return AssumptionCheck(
            name="Residual variance by condition",
            status="warning",
            detail=(
                f"Bartlett's test rejected equal residual variances at alpha = "
                f"{result.params.alpha} (p = {homogeneity.p_value:.6g})."
            ),
        )
    return AssumptionCheck(
        name="Residual variance by condition",
        status="passed",
        detail=(
            f"Bartlett's test did not reject equal residual variances at alpha = "
            f"{result.params.alpha} (p = {homogeneity.p_value:.6g})."
        ),
    )


def _missingness_rate_check(result: RepeatedMeasuresMixedModelResult) -> AssumptionCheck:
    test = result.missingness_rate_test
    if not test.available or test.p_value is None:
        return AssumptionCheck(
            name="Missing data by condition",
            status="not_applicable",
            detail=test.note or "The missing-cell rate comparison is not available.",
        )
    if test.p_value < result.params.alpha:
        return AssumptionCheck(
            name="Missing data by condition",
            status="warning",
            detail=(
                f"Missing-cell rates differed by condition at alpha = "
                f"{result.params.alpha} (p = {test.p_value:.6g})."
            ),
        )
    return AssumptionCheck(
        name="Missing data by condition",
        status="passed",
        detail=(
            f"No evidence that missing-cell rates differed by condition at alpha = "
            f"{result.params.alpha} (p = {test.p_value:.6g})."
        ),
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
        _residual_normality_check(result),
        _residual_homogeneity_check(result),
        _missingness_rate_check(result),
        _diagnostics_check(result),
        _design_check(result),
    ]
