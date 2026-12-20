"""Wilcoxon signed-rank test helpers for the one-sample analysis.

Follows base R ``wilcox.test`` (R 4.6.2): exact conditional distribution for
``n < 50``, normal approximation otherwise, exact order-statistic CI when there
are no ties/zeros, and normal-approximation CI inversion otherwise. See
``docs/stats/one-sample.md`` for formulas and validation notes.
"""

from __future__ import annotations

import math
from typing import Literal

import numpy as np
from scipy import stats
from scipy.optimize import brentq

from app.stats.one_sample_models import (
    CiMethod,
    OneSampleParams,
    WilcoxonResult,
)

__all__ = ["compute_wilcoxon_test"]

# R's wilcox.test uses the exact distribution when n < 50.
_EXACT_MAX_N = 50
# Computing all Walsh averages is quadratic; skip the Hodges-Lehmann estimate for
# very large columns so a request cannot exhaust memory.
_HL_MAX_N = 2000
_EPS = 10 * np.finfo(float).eps


def _finite_or_none(value: float) -> float | None:
    return value if math.isfinite(value) else None


def _rank_average(values: np.ndarray) -> np.ndarray:
    if values.size == 0:
        return np.asarray([], dtype=float)
    return np.asarray(stats.rankdata(np.abs(values), method="average"), dtype=float)


def _signrank_counts(ranks: list[float]) -> tuple[list[int], int, int]:
    """Exact subset-sum distribution of the signed ranks.

    Returns ``(counts, total, scale)`` where ``counts[s]`` is the number of sign
    assignments whose positive sum equals ``s / scale``. Ranks are doubled when
    mid-ranks are half-integers so the dynamic program stays integral.
    """
    scale = 1 if all(float(rank).is_integer() for rank in ranks) else 2
    scaled = [int(round(scale * rank)) for rank in ranks]
    total = sum(scaled)
    counts = [0] * (total + 1)
    counts[0] = 1
    current = 0
    for rank in scaled:
        for subtotal in range(current, -1, -1):
            if counts[subtotal]:
                counts[subtotal + rank] += counts[subtotal]
        current += rank
    return counts, total, scale


def _exact_p_value(v: float, ranks: list[float], alternative: str) -> float:
    counts, total, scale = _signrank_counts(ranks)
    index = min(max(int(round(scale * v)), 0), total)
    denominator = float(2 ** len(ranks))
    p_lower = float(sum(counts[: index + 1])) / denominator
    p_upper = float(sum(counts[index:])) / denominator
    if alternative == "two-sided":
        return min(1.0, 2.0 * min(p_lower, p_upper))
    if alternative == "greater":
        return p_upper
    return p_lower


def _qsignrank(probability: float, n: int) -> int:
    counts, total, scale = _signrank_counts([float(rank) for rank in range(1, n + 1)])
    denominator = 2**n
    cumulative = 0
    for index, count in enumerate(counts):
        cumulative += count
        if cumulative / denominator >= probability:
            return index // scale
    return total // scale


def _walsh_averages(values: np.ndarray) -> np.ndarray:
    n = values.size
    if n == 0:
        return np.asarray([], dtype=float)
    sums = values[:, None] + values[None, :]
    return np.asarray(np.sort(sums[np.triu_indices(n)]) / 2.0, dtype=float)


def _exact_ci(
    values: np.ndarray, alternative: str, confidence_level: float
) -> tuple[float | None, float | None, float | None, str | None]:
    """Distribution-free CI from signed-rank order statistics (no ties/zeros)."""
    n = int(values.size)
    alpha = 1.0 - confidence_level
    diffs = _walsh_averages(values)
    total = n * (n + 1) // 2
    counts, _, scale = _signrank_counts([float(rank) for rank in range(1, n + 1)])
    denominator = float(2**n)

    def cdf(rank_sum: float) -> float:
        index = int(round(scale * rank_sum))
        return float(sum(counts[: index + 1])) / denominator

    def lower_tail_rank(probability: float) -> int:
        rank_sum = _qsignrank(probability, n)
        if cdf(rank_sum) <= probability + _EPS:
            rank_sum += 1
        return rank_sum

    if alternative == "two-sided":
        qu = lower_tail_rank(alpha / 2.0)
        if qu <= 0:
            return None, None, 1.0, None
        ql = total - qu
        achieved = 2.0 * cdf(qu - 1)
        return float(diffs[qu - 1]), float(diffs[ql]), 1.0 - achieved, None
    qu = lower_tail_rank(alpha)
    if qu <= 0:
        return None, None, 1.0, None
    achieved = cdf(qu - 1)
    if alternative == "greater":
        return float(diffs[qu - 1]), None, 1.0 - achieved, None
    ql = total - qu
    return None, float(diffs[ql]), 1.0 - achieved, None


def _tie_sizes(ranks: np.ndarray) -> list[int]:
    if ranks.size == 0:
        return []
    _, counts = np.unique(ranks, return_counts=True)
    return [int(count) for count in counts]


def _wilcoxon_z(
    location: float,
    values: np.ndarray,
    alternative: str,
    continuity_correction: bool,
) -> float | None:
    differences = values - location
    differences = differences[differences != 0]
    n = differences.size
    if n == 0:
        return None
    ranks = _rank_average(differences)
    statistic = float(np.sum(ranks[differences > 0]))
    mean = n * (n + 1) / 4.0
    variance = n * (n + 1) * (2 * n + 1) / 24.0
    variance -= sum(t**3 - t for t in _tie_sizes(ranks)) / 48.0
    if variance <= 0:
        return None
    difference = statistic - mean
    correction = 0.0
    if continuity_correction:
        if alternative == "two-sided":
            correction = 0.0 if difference == 0 else 0.5 * math.copysign(1.0, difference)
        elif alternative == "greater":
            correction = 0.5
        else:
            correction = -0.5
    return float((difference - correction) / math.sqrt(variance))


def _normal_p_value(z: float, alternative: str) -> float:
    if alternative == "two-sided":
        return min(1.0, 2.0 * float(stats.norm.sf(abs(z))))
    if alternative == "greater":
        return float(stats.norm.sf(z))
    return float(stats.norm.cdf(z))


def _normal_ci(
    values: np.ndarray,
    alternative: str,
    confidence_level: float,
    continuity_correction: bool,
) -> tuple[float | None, float | None, float | None, str | None]:
    """CI by inverting the normal approximation, following R's asymptotic CI."""
    alpha = 1.0 - confidence_level
    low = float(np.min(values))
    high = float(np.max(values))
    if high <= low:
        return None, None, None, "Confidence interval is not computable for these data."
    w_low = _wilcoxon_z(low, values, alternative, continuity_correction)
    w_high = _wilcoxon_z(high, values, alternative, continuity_correction)
    if w_low is None or w_high is None:
        return None, None, None, "Confidence interval is not computable for these data."

    def objective(location: float, target: float) -> float:
        z_value = _wilcoxon_z(location, values, alternative, continuity_correction)
        return math.nan if z_value is None else z_value - target

    def root(target: float) -> float | None:
        try:
            return float(brentq(lambda location: objective(location, target), low, high))
        except (ValueError, RuntimeError):
            return None

    if alternative == "two-sided":
        while alpha < 1.0:
            if (
                w_low - float(stats.norm.isf(alpha / 2.0)) < 0
                or w_high - float(stats.norm.ppf(alpha / 2.0)) > 0
            ):
                alpha *= 2.0
            else:
                break
        if alpha >= 1.0:
            median = float(np.median(values))
            return median, median, 1.0 - min(1.0, alpha), None
        lower = root(float(stats.norm.isf(alpha / 2.0)))
        upper = root(float(stats.norm.ppf(alpha / 2.0)))
        if lower is None or upper is None:
            return None, None, None, "Confidence interval is not computable for these data."
        return lower, upper, 1.0 - alpha, None
    if alternative == "greater":
        while alpha < 1.0 and w_low - float(stats.norm.isf(alpha)) < 0:
            alpha *= 2.0
        if alpha >= 1.0:
            median = float(np.median(values))
            return median, None, 1.0 - min(1.0, alpha), None
        lower = root(float(stats.norm.isf(alpha)))
        if lower is None:
            return None, None, None, "Confidence interval is not computable for these data."
        return lower, None, 1.0 - alpha, None
    while alpha < 1.0 and w_high - float(stats.norm.ppf(alpha / 2.0)) > 0:
        alpha *= 2.0
    if alpha >= 1.0:
        median = float(np.median(values))
        return None, median, 1.0 - min(1.0, alpha), None
    upper = root(float(stats.norm.ppf(alpha)))
    if upper is None:
        return None, None, None, "Confidence interval is not computable for these data."
    return None, upper, 1.0 - alpha, None


def compute_wilcoxon_test(
    values: np.ndarray, null_value: float, params: OneSampleParams
) -> WilcoxonResult:
    n = values.size
    if n == 0:
        return WilcoxonResult(available=False, note="No numeric values")
    differences = values - null_value
    zeros = int(np.sum(differences == 0))
    nonzero = differences[differences != 0]
    n_used = int(nonzero.size)
    ranks_all = _rank_average(differences)
    ranks_nonzero = _rank_average(nonzero)
    statistic = float(np.sum(ranks_all[differences > 0]))
    nonzero_ranks = ranks_all[differences != 0]
    has_ties_all = len(np.unique(ranks_all)) < ranks_all.size
    has_ties_nonzero = len(np.unique(ranks_nonzero)) < ranks_nonzero.size

    notes: list[str] = []
    if zeros:
        notes.append(f"{zeros} zero difference(s) were discarded for the test statistic.")
    if has_ties_nonzero:
        notes.append("Ties among absolute differences are present.")

    z: float | None = None
    method: Literal["exact", "normal_approximation"]
    ties: bool
    if n < _EXACT_MAX_N:
        method = "exact"
        ties = bool(has_ties_all)
        p_value = _exact_p_value(statistic, [float(r) for r in nonzero_ranks], params.alternative)
    else:
        method = "normal_approximation"
        ties = bool(has_ties_nonzero)
        statistic = float(np.sum(ranks_nonzero[nonzero > 0]))
        z = _wilcoxon_z(null_value, values, params.alternative, params.continuity_correction)
        if z is None:
            return WilcoxonResult(
                available=False,
                method=method,
                zeros=zeros,
                ties=ties,
                n_used=n_used,
                note=(
                    "Normal approximation is not computable "
                    "(no nonzero differences or zero variance)"
                ),
            )
        p_value = _normal_p_value(z, params.alternative)

    pseudo_median: float | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None
    ci_method: CiMethod | None = None
    achieved: float | None = None
    if n <= _HL_MAX_N:
        pseudo_median = float(np.median(_walsh_averages(values)))
        if method == "exact" and not ties and zeros == 0:
            ci_method = "exact"
            ci_lower, ci_upper, achieved, ci_note = _exact_ci(
                values, params.alternative, params.confidence_level
            )
        else:
            ci_method = "normal_approximation"
            ci_lower, ci_upper, achieved, ci_note = _normal_ci(
                values,
                params.alternative,
                params.confidence_level,
                params.continuity_correction,
            )
        if ci_note:
            notes.append(ci_note)
        if method == "exact" and (ties or zeros):
            notes.append(
                "Confidence interval uses the normal approximation because ties or "
                "zero differences are present."
            )
    else:
        notes.append(
            f"Hodges-Lehmann estimate and confidence interval are not computed for n > {_HL_MAX_N}."
        )

    total_rank = n_used * (n_used + 1) / 2.0
    nonzero_positive_rank = float(np.sum(ranks_nonzero[nonzero > 0]))
    effect_size = (
        (2.0 * nonzero_positive_rank - total_rank) / total_rank if total_rank > 0 else None
    )

    return WilcoxonResult(
        available=True,
        statistic=statistic,
        p_value=min(1.0, max(0.0, p_value)),
        method=method,
        z=z,
        effect_size=(_finite_or_none(effect_size) if effect_size is not None else None),
        pseudo_median=(_finite_or_none(pseudo_median) if pseudo_median is not None else None),
        ci_lower=_finite_or_none(ci_lower) if ci_lower is not None else None,
        ci_upper=_finite_or_none(ci_upper) if ci_upper is not None else None,
        ci_method=ci_method,
        achieved_confidence_level=achieved,
        zeros=zeros,
        ties=bool(ties),
        n_used=n_used,
        note="; ".join(notes) if notes else None,
    )
