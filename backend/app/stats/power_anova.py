"""ANOVA power and sample size calculations."""

from __future__ import annotations

from scipy import optimize, stats

from app.stats.power_anova_models import PowerAnovaParams, PowerAnovaResult


def compute_power(
    params: PowerAnovaParams, n: float
) -> tuple[float, float, float, float, float]:
    groups = params.groups
    df_between = float(groups - 1)
    df_within = float(groups * (n - 1))
    ncp = float((groups - 1) * n * params.effect_size * params.effect_size)
    crit = float(stats.f.ppf(1.0 - params.alpha, df_between, df_within))
    power = float(1.0 - stats.ncf.cdf(crit, df_between, df_within, ncp))
    return power, df_between, df_within, ncp, crit


def solve_n(params: PowerAnovaParams, target_power: float) -> float:
    def f(n: float) -> float:
        if n < 2.0:
            return -target_power
        power, *_ = compute_power(params, n)
        return power - target_power

    lo = 2.0
    hi = 10.0
    while f(hi) < 0 and hi < 1e7:
        hi *= 2.0
    root = optimize.brentq(f, lo, hi, xtol=1e-12, rtol=1e-12, maxiter=200)
    return float(root)


def compute_power_anova(params: PowerAnovaParams) -> PowerAnovaResult:
    if params.n is None and params.power is None:
        raise ValueError("Provide either n or power.")
    if params.n is not None and params.power is not None:
        raise ValueError("Provide only one of n or power.")

    if params.n is not None:
        n = float(params.n)
        solved_for = "power"
    else:
        assert params.power is not None
        n = solve_n(params, float(params.power))
        solved_for = "n"

    power, df_between, df_within, ncp, crit = compute_power(params, n)

    from app.stats.power_anova_checks import build_power_anova_checks
    from app.stats.power_anova_summary import build_power_anova_summary

    checks = build_power_anova_checks(params)
    result = PowerAnovaResult(
        solved_for=solved_for,  # type: ignore[arg-type]
        groups=params.groups,
        effect_size=params.effect_size,
        alpha=params.alpha,
        n=n,
        power=power,
        df_between=df_between,
        df_within=df_within,
        ncp=ncp,
        critical_value=crit,
        checks=checks,
        summary="",
    )
    result.summary = build_power_anova_summary(result)
    return result
