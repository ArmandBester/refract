"""Chi-square power and sample size calculations."""

from __future__ import annotations

from scipy import optimize, stats

from app.stats.power_chisq_models import PowerChiSquareParams, PowerChiSquareResult


def compute_power(params: PowerChiSquareParams, n: float) -> tuple[float, float, float]:
    df = params.df
    ncp = n * params.effect_size * params.effect_size
    crit = float(stats.chi2.ppf(1.0 - params.alpha, df))
    power = float(1.0 - stats.ncx2.cdf(crit, df, ncp))
    return power, crit, ncp


def solve_n(params: PowerChiSquareParams, target_power: float) -> float:
    def f(n: float) -> float:
        power, _, _ = compute_power(params, n)
        return power - target_power

    lo = 1.0
    hi = 10.0
    while f(hi) < 0 and hi < 1e8:
        hi *= 2.0
    if f(hi) < 0:
        raise ValueError("Could not solve for n; try a larger effect size or lower power.")
    return float(optimize.brentq(f, lo, hi, xtol=1e-6, maxiter=200))


def compute_power_chisq(params: PowerChiSquareParams) -> PowerChiSquareResult:
    if params.n is None and params.power is None:
        raise ValueError("Provide either n or power.")
    if params.n is not None and params.power is not None:
        raise ValueError("Provide only one of n or power.")

    if params.n is not None:
        n = float(params.n)
        power, crit, ncp = compute_power(params, n)
        solved_for = "power"
    else:
        n = solve_n(params, float(params.power or 0))
        power, crit, ncp = compute_power(params, n)
        solved_for = "n"

    from app.stats.power_chisq_checks import build_power_chisq_checks
    from app.stats.power_chisq_summary import build_power_chisq_summary

    checks = build_power_chisq_checks(params)
    result = PowerChiSquareResult(
        solved_for=solved_for,  # type: ignore[arg-type]
        effect_size=params.effect_size,
        alpha=params.alpha,
        df=params.df,
        n=n,
        power=power,
        critical_value=crit,
        ncp=ncp,
        checks=checks,
        summary="",
    )
    result.summary = build_power_chisq_summary(result)
    return result
