"""Assumption checklist for logistic regression."""

from __future__ import annotations

from app.stats.common import AssumptionCheck
from app.stats.logistic_regression_models import LogisticRegressionResult

EVENTS_PER_PARAMETER_MINIMUM = 10


def build_logistic_checks(result: LogisticRegressionResult) -> list[AssumptionCheck]:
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

    if result.outcome is not None:
        checks.append(
            AssumptionCheck(
                name="Binary outcome",
                status="passed",
                detail=(
                    f"Outcome '{result.outcome.column}' uses '{result.outcome.reference_level}' "
                    f"as the reference level and '{result.outcome.event_level}' as the event."
                ),
            )
        )
    else:
        checks.append(
            AssumptionCheck(
                name="Binary outcome",
                status="not_applicable",
                detail="The outcome column is not available.",
            )
        )

    if result.n_events == 0 or result.n_non_events == 0:
        checks.append(
            AssumptionCheck(
                name="Outcome classes observed",
                status="warning",
                detail="Both outcome levels are needed in the complete rows.",
            )
        )
    else:
        checks.append(
            AssumptionCheck(
                name="Outcome classes observed",
                status="passed",
                detail=(
                    f"{result.n_events} event(s) and {result.n_non_events} non-event(s) were used."
                ),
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
                detail="No categorical predictors were selected; the outcome reference is set.",
            )
        )

    coefficient_count = max(len(result.coefficients) - 1, 0)
    if not result.available or coefficient_count == 0:
        checks.append(
            AssumptionCheck(
                name="Events per predictor coefficient",
                status="not_applicable",
                detail="The model is not available, so events per coefficient are not evaluated.",
            )
        )
    else:
        minority = min(result.n_events, result.n_non_events)
        per_parameter = minority / coefficient_count
        if per_parameter < EVENTS_PER_PARAMETER_MINIMUM:
            checks.append(
                AssumptionCheck(
                    name="Events per predictor coefficient",
                    status="warning",
                    detail=(
                        f"The smaller outcome class has {minority} row(s) for "
                        f"{coefficient_count} predictor coefficient(s) "
                        f"({per_parameter:.2g} per coefficient, below "
                        f"{EVENTS_PER_PARAMETER_MINIMUM}); estimates may be unstable."
                    ),
                )
            )
        else:
            checks.append(
                AssumptionCheck(
                    name="Events per predictor coefficient",
                    status="passed",
                    detail=(
                        f"The smaller outcome class has {minority} row(s) for "
                        f"{coefficient_count} predictor coefficient(s) "
                        f"({per_parameter:.2g} per coefficient)."
                    ),
                )
            )

    if result.available:
        checks.append(
            AssumptionCheck(
                name="Convergence and separation",
                status="passed",
                detail="The model converged with finite estimates and no separation flag.",
            )
        )
    else:
        checks.append(
            AssumptionCheck(
                name="Convergence and separation",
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


__all__ = ["EVENTS_PER_PARAMETER_MINIMUM", "build_logistic_checks"]
