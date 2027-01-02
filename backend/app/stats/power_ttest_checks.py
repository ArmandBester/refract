"""Assumption checklist for t-test power and sample size."""

from __future__ import annotations

from app.stats.common import AssumptionCheck
from app.stats.power_ttest_models import PowerTTestParams


def build_power_ttest_checks(params: PowerTTestParams) -> list[AssumptionCheck]:
    checks: list[AssumptionCheck] = []

    checks.append(
        AssumptionCheck(
            name="Positive effect size",
            status="passed" if params.effect_size > 0 else "failed",
            detail=(
                "The effect size (Cohen's d) is positive."
                if params.effect_size > 0
                else "The effect size (Cohen's d) must be positive."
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
        if 0.0 < params.power < 1.0:
            checks.append(
                AssumptionCheck(
                    name="Target power between 0 and 1",
                    status="passed",
                    detail="The target power is between 0 and 1.",
                )
            )
        else:
            checks.append(
                AssumptionCheck(
                    name="Target power between 0 and 1",
                    status="failed",
                    detail="The target power must be between 0 and 1.",
                )
            )

    if params.n is not None:
        min_n = 2.0 if params.test_type in ("one_sample", "paired") else 2.0
        if params.n >= min_n:
            checks.append(
                AssumptionCheck(
                    name="Adequate sample size",
                    status="passed",
                    detail="The sample size is large enough for the test.",
                )
            )
        else:
            checks.append(
                AssumptionCheck(
                    name="Adequate sample size",
                    status="failed",
                    detail="The sample size must be at least 2.",
                )
            )

    checks.append(
        AssumptionCheck(
            name="Normality of the underlying data",
            status="not_applicable",
            detail="Power calculation assumes the test statistic follows a t distribution.",
        )
    )

    return checks
