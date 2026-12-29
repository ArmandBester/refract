"""Assumption checklist for Poisson regression."""

from __future__ import annotations

from app.stats.common import AssumptionCheck
from app.stats.poisson_regression_models import PoissonRegressionResult

COUNTS_PER_PARAMETER_MINIMUM = 10
OVERDISPERSION_RATIO = 1.5


def build_poisson_checks(result: PoissonRegressionResult) -> list[AssumptionCheck]:
    checks: list[AssumptionCheck] = []
    if result.n_rows_excluded > 0:
        checks.append(
            AssumptionCheck(
                name="Complete observations",
                status="warning",
                detail=(
                    f"{result.n_rows_excluded} row(s) with a missing outcome or predictor "
                    "were excluded listwise."
                ),
            )
        )
    else:
        checks.append(
            AssumptionCheck(
                name="Complete observations",
                status="passed",
                detail="Every row has a value for the outcome and all selected predictors.",
            )
        )

    checks.append(
        AssumptionCheck(
            name="Non-negative outcome",
            status="passed",
            detail=(
                f"Outcome '{result.outcome.column}' ranges from "
                f"{result.outcome.min_count:g} to {result.outcome.max_count:g}."
            ),
        )
    )

    if result.total_count == 0:
        checks.append(
            AssumptionCheck(
                name="Positive outcome total",
                status="warning",
                detail="The outcome total is zero, so the model is not available.",
            )
        )
    else:
        checks.append(
            AssumptionCheck(
                name="Positive outcome total",
                status="passed",
                detail=f"The outcome total is {result.total_count:g} across the used rows.",
            )
        )

    categorical = [
        predictor for predictor in result.predictors if predictor.coding == "categorical"
    ]
    if categorical:
        listed = ", ".join(
            f"{predictor.column} = {predictor.reference_level}" for predictor in categorical
        )
        checks.append(
            AssumptionCheck(
                name="Reference levels",
                status="passed",
                detail=f"Categorical predictor reference levels: {listed}.",
            )
        )
    else:
        checks.append(
            AssumptionCheck(
                name="Reference levels",
                status="passed",
                detail="No categorical predictors were selected.",
            )
        )

    if not result.available:
        checks.append(
            AssumptionCheck(
                name="Counts per predictor coefficient",
                status="not_applicable",
                detail="The model is not available, so counts per coefficient are not evaluated.",
            )
        )
    else:
        coefficient_count = len(result.coefficients) - 1
        per_parameter = result.total_count / coefficient_count
        if per_parameter < COUNTS_PER_PARAMETER_MINIMUM:
            checks.append(
                AssumptionCheck(
                    name="Counts per predictor coefficient",
                    status="warning",
                    detail=(
                        f"The outcome total is {result.total_count:g} for "
                        f"{coefficient_count} predictor coefficient(s) "
                        f"({per_parameter:.2g} per coefficient, below "
                        f"{COUNTS_PER_PARAMETER_MINIMUM}); estimates may be unstable."
                    ),
                )
            )
        else:
            checks.append(
                AssumptionCheck(
                    name="Counts per predictor coefficient",
                    status="passed",
                    detail=(
                        f"The outcome total is {result.total_count:g} for "
                        f"{coefficient_count} predictor coefficient(s) "
                        f"({per_parameter:.2g} per coefficient)."
                    ),
                )
            )

    if not result.available:
        checks.append(
            AssumptionCheck(
                name="Overdispersion",
                status="not_applicable",
                detail="The model is not available, so overdispersion is not evaluated.",
            )
        )
    else:
        assert result.residual_degrees_of_freedom is not None
        assert result.residual_deviance is not None
        ratio = result.residual_deviance / result.residual_degrees_of_freedom
        if ratio > OVERDISPERSION_RATIO:
            checks.append(
                AssumptionCheck(
                    name="Overdispersion",
                    status="warning",
                    detail=(
                        f"Residual deviance / residual df = {ratio:.2g}, above "
                        f"{OVERDISPERSION_RATIO}; a standard Poisson model may not fit well."
                    ),
                )
            )
        else:
            checks.append(
                AssumptionCheck(
                    name="Overdispersion",
                    status="passed",
                    detail=(
                        f"Residual deviance / residual df = {ratio:.2g}, within the "
                        f"expected range for a Poisson model."
                    ),
                )
            )

    if result.available:
        checks.append(
            AssumptionCheck(
                name="Convergence",
                status="passed",
                detail="The model converged with finite estimates.",
            )
        )
    else:
        checks.append(
            AssumptionCheck(
                name="Convergence",
                status="warning",
                detail=result.note or "The model is not available.",
            )
        )

    checks.append(
        AssumptionCheck(
            name="Independent observations",
            status="not_applicable",
            detail="Rows must be independent observations; this cannot be verified automatically.",
        )
    )
    return checks


__all__ = ["COUNTS_PER_PARAMETER_MINIMUM", "OVERDISPERSION_RATIO", "build_poisson_checks"]
