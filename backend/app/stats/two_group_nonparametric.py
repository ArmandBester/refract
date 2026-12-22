"""Nonparametric two-group tests: Mann-Whitney U and Kolmogorov-Smirnov.

See :mod:`app.stats.two_group_tests` and docs/stats/two-group.md for formulas,
references, and known differences.
"""

from __future__ import annotations

import math
from collections import Counter
from typing import Literal

import numpy as np
from scipy import stats
from scipy.optimize import brentq

from app.stats.two_group_models import TwoGroupParams, TwoGroupTestResult
from app.stats.two_group_tests import _finite_or_none, _result, _unavailable

__all__ = [
    "kolmogorov_smirnov",
    "mann_whitney",
]

_EPS = 10 * np.finfo(float).eps


def _exact_mann_whitney_distribution(ranks: np.ndarray, nx: int) -> tuple[int, dict[int, int], int]:
    """Conditional distribution of U over observed pooled mid-ranks.

    Returns ``(scale, counts_by_scaled_u, total_subsets)``. Half-integer
    mid-ranks are doubled so the subset-sum dynamic program stays integral.
    """
    scale = 1 if all(float(rank).is_integer() for rank in ranks) else 2
    scaled = [int(round(scale * float(rank))) for rank in ranks]
    blocks = Counter(scaled)
    dp: list[dict[int, int]] = [dict() for _ in range(nx + 1)]
    dp[0][0] = 1
    for value, count in sorted(blocks.items()):
        new = [dict(items) for items in dp]
        for chosen in range(nx + 1):
            if not dp[chosen]:
                continue
            max_take = min(count, nx - chosen)
            for take in range(1, max_take + 1):
                weight = math.comb(count, take)
                shift = take * value
                target = new[chosen + take]
                for subtotal, ways in dp[chosen].items():
                    key = subtotal + shift
                    target[key] = target.get(key, 0) + ways * weight
        dp = new
    total = math.comb(int(ranks.size), nx)
    offset = nx * (nx + 1) // 2 * scale
    distribution = {subtotal - offset: ways for subtotal, ways in dp[nx].items()}
    return scale, distribution, total


def _exact_u_p_value(
    statistic: float, scale: int, distribution: dict[int, int], total: int, alternative: str
) -> float:
    observed = int(round(scale * statistic))
    lower = sum(ways for value, ways in distribution.items() if value <= observed) / total
    upper = sum(ways for value, ways in distribution.items() if value >= observed) / total
    if alternative == "two-sided":
        return min(1.0, 2.0 * min(lower, upper))
    if alternative == "greater":
        return upper
    return lower


def _exact_u_ci(
    x: np.ndarray,
    y: np.ndarray,
    statistic: float,
    scale: int,
    distribution: dict[int, int],
    total: int,
    alternative: str,
    confidence_level: float,
) -> tuple[float | None, float | None, float, str | None]:
    """R's exact order-statistic interval using pairwise differences."""
    nx = int(x.size)
    ny = int(y.size)
    pairs = nx * ny
    sorted_items = sorted(distribution.items())

    def cumulative(scaled_u: int) -> float:
        return sum(ways for value, ways in sorted_items if value <= scaled_u) / total

    def quantile(probability: float) -> float:
        cumulative_ways = 0
        for value, ways in sorted_items:
            cumulative_ways += ways
            if cumulative_ways / total >= probability - 1e-15:
                return value / scale
        return float(pairs)

    differences = sorted(float(a - b) for a in x for b in y)
    alpha = 1.0 - confidence_level
    tolerance = _EPS

    def p_le(u_value: float) -> float:
        return cumulative(int(round(scale * u_value)))

    if alternative == "two-sided":
        qu = quantile(alpha / 2.0)
        if p_le(qu) <= alpha / 2.0 + tolerance:
            qu += 1.0 / scale
        if qu == 0.0:
            return None, None, 1.0, "Exact confidence interval is not finite."
        ql = pairs - qu
        achieved_alpha = 2.0 * p_le(qu - 1.0 / scale)
        lower_index = int(round(qu)) - 1
        upper_index = int(round(ql))
        if not (0 <= lower_index < pairs and 0 <= upper_index < pairs):
            return (
                None,
                None,
                1.0 - min(1.0, achieved_alpha),
                "Exact interval could not be indexed.",
            )
        return (
            differences[lower_index],
            differences[upper_index],
            1.0 - achieved_alpha,
            None,
        )
    qu = quantile(alpha)
    if p_le(qu) <= alpha + tolerance:
        qu += 1.0 / scale
    if qu == 0.0:
        return None, None, 1.0, "Exact confidence interval is not finite."
    achieved_alpha = p_le(qu - 1.0 / scale)
    ql = pairs - qu
    if alternative == "greater":
        return differences[int(round(qu)) - 1], None, 1.0 - achieved_alpha, None
    return None, differences[int(round(ql))], 1.0 - achieved_alpha, None


def _mann_whitney_z(
    x: np.ndarray,
    y: np.ndarray,
    location: float,
    alternative: str,
    continuity_correction: bool,
) -> float | None:
    nx = int(x.size)
    ny = int(y.size)
    total = nx + ny
    shifted = np.concatenate([x - location, y])
    ranks = np.asarray(stats.rankdata(shifted, method="average"), dtype=float)
    statistic = float(np.sum(ranks[:nx]) - nx * (nx + 1) / 2.0)
    mean = nx * ny / 2.0
    tie_counts = Counter(float(rank) for rank in ranks)
    tie_term = sum(count**3 - count for count in tie_counts.values())
    variance = (nx * ny / 12.0) * ((total + 1.0) - tie_term / (total * (total - 1.0)))
    if variance <= 0.0 or not math.isfinite(variance):
        return None
    difference = statistic - mean
    correction = 0.0
    if continuity_correction:
        if alternative == "two-sided":
            correction = 0.0 if difference == 0.0 else 0.5 * math.copysign(1.0, difference)
        elif alternative == "greater":
            correction = 0.5
        else:
            correction = -0.5
    return float((difference - correction) / math.sqrt(variance))


def _normal_from_z(z_value: float, alternative: str) -> float:
    if alternative == "two-sided":
        return min(1.0, 2.0 * float(stats.norm.sf(abs(z_value))))
    if alternative == "greater":
        return float(stats.norm.sf(z_value))
    return float(stats.norm.cdf(z_value))


def _mann_whitney_asymptotic_ci(
    x: np.ndarray,
    y: np.ndarray,
    alternative: str,
    confidence_level: float,
    continuity_correction: bool,
) -> tuple[float | None, float | None, str | None]:
    alpha = 1.0 - confidence_level
    lower_limit = float(np.min(x) - np.max(y))
    upper_limit = float(np.max(x) - np.min(y))
    z_low = _mann_whitney_z(x, y, lower_limit, alternative, continuity_correction)
    z_high = _mann_whitney_z(x, y, upper_limit, alternative, continuity_correction)
    if z_low is None or z_high is None:
        return None, None, "Confidence interval is not computable for these data."

    def objective(location: float, target: float) -> float:
        value = _mann_whitney_z(x, y, location, alternative, continuity_correction)
        return math.nan if value is None else value - target

    def root(target: float) -> float | None:
        f_lower = z_low - target
        if f_lower <= 0.0:
            return lower_limit
        f_upper = z_high - target
        if f_upper >= 0.0:
            return upper_limit
        try:
            return float(
                brentq(
                    lambda location: objective(location, target),
                    lower_limit,
                    upper_limit,
                )
            )
        except (ValueError, RuntimeError):
            return None

    if alternative == "two-sided":
        lower = root(float(stats.norm.isf(alpha / 2.0)))
        upper = root(float(stats.norm.ppf(alpha / 2.0)))
    elif alternative == "greater":
        lower = root(float(stats.norm.isf(alpha)))
        upper = None
    else:
        lower = None
        upper = root(float(stats.norm.ppf(alpha)))
    if (alternative != "less" and lower is None) or (alternative != "greater" and upper is None):
        return None, None, "Confidence interval is not computable for these data."
    return lower, upper, None


def mann_whitney(x: np.ndarray, y: np.ndarray, params: TwoGroupParams) -> TwoGroupTestResult:
    """Mann-Whitney U (Wilcoxon rank-sum) test with R-compatible method choice."""
    nx = int(x.size)
    ny = int(y.size)
    if nx < 1 or ny < 1:
        return _unavailable("Requires at least 1 numeric value in each group")
    pooled = np.concatenate([x, y])
    ranks = np.asarray(stats.rankdata(pooled, method="average"), dtype=float)
    statistic = float(np.sum(ranks[:nx]) - nx * (nx + 1) / 2.0)
    ties = len(np.unique(pooled)) < pooled.size
    exact = nx < 50 and ny < 50
    notes: list[str] = []
    z_value: float | None = None
    if exact:
        method: Literal["exact", "normal_approximation"] = "exact"
        scale, distribution, total = _exact_mann_whitney_distribution(ranks, nx)
        p_value = _exact_u_p_value(statistic, scale, distribution, total, params.alternative)
        if not ties:
            lower, upper, achieved, ci_note = _exact_u_ci(
                x,
                y,
                statistic,
                scale,
                distribution,
                total,
                params.alternative,
                params.confidence_level,
            )
            ci_method: Literal["exact", "normal_approximation"] = "exact"
            if ci_note:
                notes.append(ci_note)
        else:
            ci_method = "normal_approximation"
            lower, upper, ci_note = _mann_whitney_asymptotic_ci(
                x,
                y,
                params.alternative,
                params.confidence_level,
                params.continuity_correction,
            )
            achieved = params.confidence_level
            if ci_note:
                notes.append(ci_note)
            notes.append(
                "Ties are present; the exact conditional p-value is used and the "
                "confidence interval uses the normal approximation."
            )
    else:
        method = "normal_approximation"
        ci_method = "normal_approximation"
        z_value = _mann_whitney_z(x, y, 0.0, params.alternative, params.continuity_correction)
        if z_value is None:
            return _unavailable(
                "Normal approximation is not computable (all observations tied or zero variance)",
                statistic=_finite_or_none(statistic),
                method=method,
                ties=ties,
                n_used=nx + ny,
            )
        p_value = _normal_from_z(z_value, params.alternative)
        lower, upper, ci_note = _mann_whitney_asymptotic_ci(
            x,
            y,
            params.alternative,
            params.confidence_level,
            params.continuity_correction,
        )
        achieved = params.confidence_level
        if ci_note:
            notes.append(ci_note)
        if ties:
            notes.append("Ties are present; the normal approximation includes a tie correction.")
    differences = sorted(float(a - b) for a in x for b in y)
    estimate = float(np.median(differences))
    effect_size = (2.0 * statistic - nx * ny) / (nx * ny)
    return _result(
        available=True,
        statistic=_finite_or_none(statistic),
        p_value=min(1.0, max(0.0, p_value)),
        estimate=_finite_or_none(estimate),
        ci_lower=_finite_or_none(lower),
        ci_upper=_finite_or_none(upper),
        ci_method=ci_method,
        achieved_confidence_level=_finite_or_none(achieved),
        effect_size=_finite_or_none(effect_size),
        method=method,
        z=_finite_or_none(z_value),
        ties=ties,
        n_used=nx + ny,
        note="; ".join(notes) if notes else None,
    )


def _ks_asymptotic_p_value(statistic: float, nx: int, ny: int, alternative: str) -> float:
    effective_n = math.sqrt(nx * ny / float(nx + ny))
    lambda_value = statistic * effective_n
    if alternative == "two-sided":
        return min(1.0, max(0.0, float(stats.kstwobign.sf(lambda_value))))
    return min(1.0, max(0.0, math.exp(-2.0 * lambda_value * lambda_value)))


def kolmogorov_smirnov(x: np.ndarray, y: np.ndarray, params: TwoGroupParams) -> TwoGroupTestResult:
    """Two-sample Kolmogorov-Smirnov test matching R's method-selection convention."""
    nx = int(x.size)
    ny = int(y.size)
    if nx < 1 or ny < 1:
        return _unavailable("Requires at least 1 numeric value in each group")
    pooled = np.concatenate([x, y])
    ties = len(np.unique(pooled)) < pooled.size
    exact = (not ties) and nx * ny < 10000
    notes: list[str] = []
    if exact:
        result = stats.ks_2samp(x, y, alternative=params.alternative, method="exact")
        statistic = float(result.statistic)
        p_value = float(result.pvalue)
        method: Literal["exact", "asymptotic"] = "exact"
    else:
        result = stats.ks_2samp(x, y, alternative=params.alternative, method="asymp")
        statistic = float(result.statistic)
        if statistic == 0.0:
            statistic = 0.0
        p_value = _ks_asymptotic_p_value(statistic, nx, ny, params.alternative)
        method = "asymptotic"
        if ties:
            notes.append(
                "Ties are present; the asymptotic p-value is used instead of the "
                "continuous-distribution exact p-value."
            )
        elif nx * ny >= 10000:
            notes.append("Sample sizes are large; the asymptotic p-value is used.")
    return _result(
        available=True,
        statistic=_finite_or_none(statistic),
        p_value=min(1.0, max(0.0, p_value)),
        method=method,
        ties=ties,
        n_used=nx + ny,
        note="; ".join(notes) if notes else None,
    )
