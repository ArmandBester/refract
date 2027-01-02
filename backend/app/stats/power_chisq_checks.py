"""Assumption checklist for chi-square power and sample size."""

from __future__ import annotations

from app.stats.common import AssumptionCheck
from app.stats.power_chisq_models import PowerChiSquareParams


def build_power_chisq_checks(params: PowerChiSquareParams) -> list[AssumptionCheck]:
    checks: list[AssumptionCheck] = []

    checks.append(
        AssumptionCheck(
            name="Positive effect size",
            status="passed" if params.effect_size > 0 else "failed",
            detail=(
                "Cohen's w is positive."
                if params.effect_size > 0
                else "Cohen's w must be positive."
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
                status="passed" if params.n >= 1 else "failed",
                detail=(
                    "The sample size is large enough."
                    if params.n >= 1
                    else "The sample size must be at least 1."
                ),
            )
        )

    checks.append(
        AssumptionCheck(
            name="Expected cell counts",
            status="not_applicable",
            detail="Power calculation assumes the chi-square approximation is adequate.",
        )
    )

    return checks
