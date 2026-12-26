"""Assumption checklist for Cox proportional-hazards regression."""

from __future__ import annotations

from app.stats.common import AssumptionCheck
from app.stats.cox_models import CoxResult


def build_cox_checks(result: CoxResult) -> list[AssumptionCheck]:
    checks: list[AssumptionCheck] = []
    if result.n_excluded > 0:
        checks.append(
            AssumptionCheck(
                name="Complete observations",
                status="warning",
                detail=(
                    f"{result.n_excluded} row(s) were excluded from the Cox model; "
                    "see the notes for the reasons."
                ),
            )
        )
    else:
        checks.append(
            AssumptionCheck(
                name="Complete observations",
                status="passed",
                detail="Every row has a valid time, event, group, and covariate value.",
            )
        )
    if result.n_events == 0:
        checks.append(
            AssumptionCheck(
                name="Events observed",
                status="warning",
                detail="No events were observed; Cox regression is unavailable.",
            )
        )
    else:
        checks.append(
            AssumptionCheck(
                name="Events observed",
                status="passed",
                detail=f"{result.n_events} event(s) were observed.",
            )
        )
    if result.available:
        checks.append(
            AssumptionCheck(
                name="Predictors",
                status="passed",
                detail=(
                    f"{len(result.predictors)} predictor column(s) entered the model "
                    f"with {len(result.coefficients)} coefficient(s)."
                ),
            )
        )
    else:
        checks.append(
            AssumptionCheck(
                name="Predictors",
                status="not_applicable",
                detail="The Cox model could not be fitted, so predictors are not evaluated.",
            )
        )
    ph = result.ph_test
    if not result.available:
        checks.append(
            AssumptionCheck(
                name="Proportional hazards",
                status="not_applicable",
                detail="The proportional-hazards test needs a fitted Cox model.",
            )
        )
    elif not ph.available or ph.global_p_value is None:
        checks.append(
            AssumptionCheck(
                name="Proportional hazards",
                status="not_applicable",
                detail=ph.note or "The proportional-hazards test is unavailable.",
            )
        )
    elif ph.global_p_value <= result.params.alpha:
        checks.append(
            AssumptionCheck(
                name="Proportional hazards",
                status="warning",
                detail=(
                    f"The global proportional-hazards test rejected at alpha = "
                    f"{result.params.alpha}; interpret hazard ratios with care."
                ),
            )
        )
    else:
        checks.append(
            AssumptionCheck(
                name="Proportional hazards",
                status="passed",
                detail=(
                    f"The global proportional-hazards test did not reject at alpha = "
                    f"{result.params.alpha}."
                ),
            )
        )
    checks.append(
        AssumptionCheck(
            name="Independent subjects",
            status="not_applicable",
            detail=("Rows must be independent subjects; these cannot be verified automatically."),
        )
    )
    return checks


__all__ = ["build_cox_checks"]
