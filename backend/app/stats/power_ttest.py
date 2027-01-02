"""Pure t-test power and sample size calculations."""

from __future__ import annotations

import math

from scipy import optimize, stats

from app.stats.power_ttest_checks import build_power_ttest_checks
from app.stats.power_ttest_models import (
    PowerTTestParams,
    PowerTTestResult,
    PowerTTestType,
)
from app.stats.power_ttest_summary import build_power_ttest_summary


def _df_n_for_type(test_type: PowerTTestType, n: float) -> tuple[float, float]:
    tsample = 1.0 if test_type in ("one_sample", "paired") else 2.0
    df = max(1e-7, n - 1.0) * tsample
    return df, n


def _ncp(test_type: PowerTTestType, effect_size: float, n: float) -> float:
    if test_type == "one_sample" or test_type == "paired":
        return effect_size * math.sqrt(n)
    return effect_size * math.sqrt(n / 2.0)


def compute_power(
    params: PowerTTestParams, n: float
) -> tuple[float, float, float, float | None]:
    df, _ = _df_n_for_type(params.test_type, n)
    if n <= 1.0:
        ncp = _ncp(params.test_type, params.effect_size, n)
        sign = -1.0 if params.alternative == "less" else 1.0
        return 0.0, df, sign * ncp, None
    sign = -1.0 if params.alternative == "less" else 1.0
    ncp = sign * _ncp(params.test_type, params.effect_size, n)
    if params.alternative == "two_sided":
        tcrit = float(stats.t.ppf(1.0 - params.alpha / 2.0, df))
        if params.strict:
            power = float(stats.nct.cdf(-tcrit, df, ncp)) + (
                1.0 - float(stats.nct.cdf(tcrit, df, ncp))
            )
        else:
            power = 1.0 - float(stats.nct.cdf(tcrit, df, ncp))
        critical = tcrit
    elif params.alternative == "greater":
        tcrit = float(stats.t.ppf(1.0 - params.alpha, df))
        power = 1.0 - float(stats.nct.cdf(tcrit, df, ncp))
        critical = tcrit
    else:  # less
        tcrit = float(stats.t.ppf(params.alpha, df))
        power = float(stats.nct.cdf(tcrit, df, ncp))
        critical = tcrit
    return power, df, ncp, critical


def solve_n(params: PowerTTestParams, target_power: float) -> float:
    def f(n: float) -> float:
        if n <= 1.0:
            return -target_power
        power, _, _, _ = compute_power(params, n)
        return power - target_power

    # bracket
    lo = 2.0
    hi = 10.0
    while f(hi) < 0 and hi < 1e7:
        hi *= 2.0
    root = optimize.brentq(f, lo, hi, xtol=1e-12, rtol=1e-12, maxiter=200)
    return float(root)


def compute_power_ttest(params: PowerTTestParams) -> PowerTTestResult:
    notes: list[str] = []
    if params.n is None and params.power is None:
        raise ValueError("Provide either n or power.")
    if params.n is not None and params.power is not None:
        raise ValueError("Provide only one of n or power.")
    if params.n is not None:
        n = float(params.n)
        power, df, ncp, crit = compute_power(params, n)
        checks = build_power_ttest_checks(params)
        result = PowerTTestResult(
            solved_for="power",
            test_type=params.test_type,
            alternative=params.alternative,
            alpha=params.alpha,
            effect_size=params.effect_size,
            n=n,
            power=power,
            df=df,
            ncp=ncp,
            critical_value=crit,
            notes=notes,
            checks=checks,
            summary="",
        )
        result.summary = build_power_ttest_summary(result)
        return result
    # solve for n
    assert params.power is not None
    n = solve_n(params, float(params.power))
    power, df, ncp, crit = compute_power(params, n)
    checks = build_power_ttest_checks(params)
    result = PowerTTestResult(
        solved_for="n",
        test_type=params.test_type,
        alternative=params.alternative,
        alpha=params.alpha,
        effect_size=params.effect_size,
        n=n,
        power=power,
        df=df,
        ncp=ncp,
        critical_value=crit,
        notes=notes,
        checks=checks,
        summary="",
    )
    result.summary = build_power_ttest_summary(result)
    return result
