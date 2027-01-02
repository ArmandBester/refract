"""Assumption checklist for ANOVA power and sample size."""

from __future__ import annotations

from app.stats.common import AssumptionCheck
from app.stats.power_anova_models import PowerAnovaParams


def build_power_anova_checks(params: PowerAnovaParams) -> list[AssumptionCheck]:
    checks: list[AssumptionCheck] = []

    checks.append(
        AssumptionCheck(
            name="At least 2 groups",
            status="passed" if params.groups >= 2 else "failed",
            detail="There are at least 2 groups."
            if params.groups >= 2
            else "There must be at least 2 groups.",
        )
    )

    checks.append(
        AssumptionCheck(
            name="Positive effect size",
            status="passed" if params.effect_size > 0 else "failed",
            detail="Cohen's f is positive."
            if params.effect_size > 0
            else "Cohen's f must be positive.",
        )
    )

    checks.append(
        AssumptionCheck(
            name="Alpha between 0 and 1",
            status="passed" if 0.0 < params.alpha < 1.0 else "failed",
            detail="The significance level is between 0 and 1."
            if 0.0 < params.alpha < 1.0
            else "The significance level must be between 0 and 1.",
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
                detail="The target power is between 0 and 1."
                if 0.0 < params.power < 1.0
                else "The target power must be between 0 and 1.",
            )
        )

    if params.n is not None:
        checks.append(
            AssumptionCheck(
                name="Adequate sample size",
                status="passed" if params.n >= 2 else "failed",
                detail="The sample size per group is large enough."
                if params.n >= 2
                else "The sample size per group must be at least 2.",
            )
        )

    checks.append(
        AssumptionCheck(
            name="Balanced groups",
            status="not_applicable",
            detail="Power calculation assumes equal group sizes.",
        )
    )

    return checks
