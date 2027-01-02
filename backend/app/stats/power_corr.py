"""Correlation power and sample size calculations.

Reference: R ``pwr::pwr.r.test`` (arctanh transformation).
"""

from __future__ import annotations

import math

from scipy import optimize, stats

from app.stats.power_corr_checks import build_power_corr_checks
from app.stats.power_corr_models import PowerCorrelationParams, PowerCorrelationResult
from app.stats.power_corr_summary import build_power_corr_summary


def _power(params: PowerCorrelationParams, n: float) -> tuple[float, float]:
    alternative = params.alternative
    r = params.effect_size
    alpha = params.alpha

    if alternative == "less":
        r = -r
    if alternative == "two_sided":
        r = abs(r)

    df = n - 2.0
    if alternative in ("greater", "less"):
        ttt = float(stats.t.ppf(1.0 - alpha, df))
    else:
        ttt = float(stats.t.ppf(1.0 - alpha / 2.0, df))

    critical = math.sqrt(ttt * ttt / (ttt * ttt + n - 2.0))
    zr = math.atanh(r) + r / (2.0 * (n - 1.0))
    zrc = math.atanh(critical)
    scale = math.sqrt(n - 3.0)

    if alternative == "two_sided":
        power = float(stats.norm.cdf((zr - zrc) * scale)) + float(
            stats.norm.cdf((-zr - zrc) * scale)
        )
    else:
        power = float(stats.norm.cdf((zr - zrc) * scale))
    return power, critical


def compute_power(params: PowerCorrelationParams, n: float) -> tuple[float, float]:
    if n < 4.0:
        raise ValueError("Number of observations must be at least 4.")
    return _power(params, n)


def solve_n(params: PowerCorrelationParams, target_power: float) -> float:
    def f(n: float) -> float:
        if n < 4.0:
            return -target_power
        power, _ = _power(params, n)
        return power - target_power

    lo = 4.0 + 1e-10
    hi = 10.0
    while f(hi) < 0 and hi < 1e9:
        hi *= 2.0
    if f(hi) < 0:
        raise ValueError(
            "Could not solve for n; try a larger effect size or lower power."
        )
    root = optimize.brentq(f, lo, hi, xtol=1e-12, rtol=1e-12, maxiter=500)
    return float(root)


def compute_power_corr(params: PowerCorrelationParams) -> PowerCorrelationResult:
    if params.n is None and params.power is None:
        raise ValueError("Provide either n or power.")
    if params.n is not None and params.power is not None:
        raise ValueError("Provide only one of n or power.")

    if params.n is not None:
        n = float(params.n)
        power, crit = compute_power(params, n)
        solved_for = "power"
    else:
        assert params.power is not None
        n = solve_n(params, float(params.power))
        power, crit = compute_power(params, n)
        solved_for = "n"

    checks = build_power_corr_checks(params)
    result = PowerCorrelationResult(
        solved_for=solved_for,  # type: ignore[arg-type]
        alternative=params.alternative,
        alpha=params.alpha,
        effect_size=params.effect_size,
        n=n,
        power=power,
        critical_value=crit,
        checks=checks,
        summary="",
    )
    result.summary = build_power_corr_summary(result)
    return result
