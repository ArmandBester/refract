"""Assumption checklist for correlation power and sample size."""

from __future__ import annotations

from app.stats.common import AssumptionCheck
from app.stats.power_corr_models import PowerCorrelationParams


def build_power_corr_checks(params: PowerCorrelationParams) -> list[AssumptionCheck]:
    checks: list[AssumptionCheck] = []

    checks.append(
        AssumptionCheck(
            name="Effect size within range",
            status="passed" if abs(params.effect_size) < 1.0 else "failed",
            detail=(
                "The correlation is between -1 and 1."
                if abs(params.effect_size) < 1.0
                else "The correlation must be between -1 and 1."
            ),
        )
    )

    checks.append(
        AssumptionCheck(
            name="Alpha between 0 and 1",
            status="passed" if 0.0 < params.alpha < 1.0 else "failed",
            detail=(
                "The significance level is between 0 and 1."
                if 0.0 < params.alpha < 1.0
                else "The significance level must be between 0 and 1."
            ),
        )
    )

    if params.n is None and params.power is None:
        checks.append(
            AssumptionCheck(
                name="Exactly one of n or power",
                status="failed",
                detail="Provide either n or power, not neither.",
            )
        )
    elif params.n is not None and params.power is not None:
        checks.append(
            AssumptionCheck(
                name="Exactly one of n or power",
                status="failed",
                detail="Provide only one of n or power, not both.",
            )
        )
    else:
        checks.append(
            AssumptionCheck(
                name="Exactly one of n or power",
                status="passed",
                detail="Exactly one of n or power was provided.",
            )
        )

    if params.power is not None:
        checks.append(
            AssumptionCheck(
                name="Target power between 0 and 1",
                status="passed" if 0.0 < params.power < 1.0 else "failed",
                detail=(
                    "The target power is between 0 and 1."
                    if 0.0 < params.power < 1.0
                    else "The target power must be between 0 and 1."
                ),
            )
        )

    if params.n is not None:
        checks.append(
            AssumptionCheck(
                name="Adequate sample size",
                status="passed" if params.n >= 4 else "failed",
                detail=(
                    "The sample size is at least 4."
                    if params.n >= 4
                    else "The sample size must be at least 4."
                ),
            )
        )

    checks.append(
        AssumptionCheck(
            name="Bivariate normality",
            status="not_applicable",
            detail="Power calculation assumes the data are bivariate normal.",
        )
    )

    return checks
