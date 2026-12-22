"""Test implementations for two-group comparisons.

Parametric t tests follow base R ``t.test`` (R 4.6.2). Paired Wilcoxon reuses
the R-matched signed-rank implementation from the one-sample analysis.
Mann-Whitney p-values on the exact path use the conditional permutation
distribution over observed mid-ranks (matching R even with ties); paired
normal-approximation confidence intervals follow R's root inversion. The
two-sample Kolmogorov-Smirnov test lives in :mod:`app.stats.two_group_nonparametric`.
See docs/stats/two-group.md for formulas and known differences.
"""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from app.stats.one_sample_models import OneSampleParams
from app.stats.one_sample_wilcoxon import compute_wilcoxon_test
from app.stats.two_group_models import TwoGroupParams, TwoGroupTestResult

__all__ = [
    "paired_t",
    "paired_wilcoxon",
    "unpaired_t",
]

_EPS = 10 * np.finfo(float).eps


def _finite_or_none(value: float | None) -> float | None:
    if value is None:
        return None
    return value if math.isfinite(value) else None


def _result(*, available: bool, note: str | None = None, **values: object) -> TwoGroupTestResult:
    return TwoGroupTestResult(available=available, note=note, **values)  # type: ignore[arg-type]


def _unavailable(note: str, **extras: object) -> TwoGroupTestResult:
    return _result(available=False, note=note, **extras)


def _t_p_value(statistic: float, df: float, alternative: str) -> float:
    if alternative == "two-sided":
        value = 2.0 * float(stats.t.sf(abs(statistic), df))
    elif alternative == "greater":
        value = float(stats.t.sf(statistic, df))
    else:
        value = float(stats.t.cdf(statistic, df))
    return min(1.0, max(0.0, value))


def _t_interval(
    estimate: float,
    stderr: float,
    df: float,
    alternative: str,
    confidence_level: float,
) -> tuple[float | None, float | None]:
    if alternative == "two-sided":
        critical = float(stats.t.ppf(1.0 - (1.0 - confidence_level) / 2.0, df))
        return estimate - critical * stderr, estimate + critical * stderr
    critical = float(stats.t.ppf(confidence_level, df))
    if alternative == "greater":
        return estimate - critical * stderr, None
    return None, estimate + critical * stderr


def unpaired_t(x: np.ndarray, y: np.ndarray, params: TwoGroupParams) -> TwoGroupTestResult:
    """Student (equal-variance) or Welch two-sample t test."""
    nx = int(x.size)
    ny = int(y.size)
    if nx < 2 or ny < 2:
        return _unavailable("Requires at least 2 numeric values in each group")
    mean_x = math.fsum(float(value) for value in x) / nx
    mean_y = math.fsum(float(value) for value in y) / ny
    var_x = float(np.var(x, ddof=1))
    var_y = float(np.var(y, ddof=1))
    estimate = mean_x - mean_y
    if params.test == "student_t":
        df = float(nx + ny - 2)
        pooled_var = ((nx - 1) * var_x + (ny - 1) * var_y) / df
        stderr = math.sqrt(pooled_var * (1.0 / nx + 1.0 / ny))
    else:
        stderr_x = math.sqrt(var_x / nx)
        stderr_y = math.sqrt(var_y / ny)
        stderr = math.sqrt(stderr_x**2 + stderr_y**2)
        denominator = stderr_x**4 / (nx - 1) + stderr_y**4 / (ny - 1)
        if denominator <= 0.0 or not math.isfinite(denominator):
            df = float("nan")
        else:
            df = stderr**4 / denominator
        pooled_var = ((nx - 1) * var_x + (ny - 1) * var_y) / float(nx + ny - 2)
    if stderr <= 0.0 or not math.isfinite(stderr):
        return _unavailable("Pooled standard error is zero; the t statistic is undefined")
    if not math.isfinite(df) or df <= 0.0:
        return _unavailable("Degrees of freedom are not computable for these data")
    statistic = estimate / stderr
    p_value = _t_p_value(statistic, df, params.alternative)
    lower, upper = _t_interval(estimate, stderr, df, params.alternative, params.confidence_level)
    pooled_sd = math.sqrt(pooled_var) if pooled_var >= 0.0 else float("nan")
    effect_size = estimate / pooled_sd if pooled_sd > 0.0 else None
    return _result(
        available=True,
        statistic=_finite_or_none(statistic),
        df=float(df),
        p_value=p_value,
        estimate=_finite_or_none(estimate),
        ci_lower=_finite_or_none(lower),
        ci_upper=_finite_or_none(upper),
        achieved_confidence_level=params.confidence_level,
        effect_size=_finite_or_none(effect_size),
    )


def paired_t(differences: np.ndarray, params: TwoGroupParams) -> TwoGroupTestResult:
    """Paired t test on already-aligned differences."""
    n = int(differences.size)
    if n < 2:
        return _unavailable("Requires at least 2 complete pairs")
    mean = float(np.mean(differences))
    sd = float(np.std(differences, ddof=1))
    if sd == 0.0 or not math.isfinite(sd):
        return _unavailable("All paired differences are identical; the t statistic is undefined")
    stderr = sd / math.sqrt(n)
    statistic = mean / stderr
    df = float(n - 1)
    p_value = _t_p_value(statistic, df, params.alternative)
    lower, upper = _t_interval(mean, stderr, df, params.alternative, params.confidence_level)
    return _result(
        available=True,
        statistic=_finite_or_none(statistic),
        df=df,
        p_value=p_value,
        estimate=_finite_or_none(mean),
        ci_lower=_finite_or_none(lower),
        ci_upper=_finite_or_none(upper),
        achieved_confidence_level=params.confidence_level,
        effect_size=_finite_or_none(mean / sd),
    )


def paired_wilcoxon(differences: np.ndarray, params: TwoGroupParams) -> TwoGroupTestResult:
    """Paired Wilcoxon signed-rank test using the one-sample R-matched engine."""
    if differences.size == 0:
        return _unavailable(
            "Requires at least 1 complete pair",
            zeros=0,
            ties=False,
            n_used=0,
        )
    one_params = OneSampleParams(
        test="wilcoxon",
        null_value=0.0,
        alternative=params.alternative,
        confidence_level=params.confidence_level,
        alpha=params.alpha,
        continuity_correction=params.continuity_correction,
    )
    result = compute_wilcoxon_test(differences, 0.0, one_params)
    if not result.available:
        return _unavailable(
            result.note or "Wilcoxon signed-rank test is unavailable",
            statistic=_finite_or_none(result.statistic),
            method=result.method,
            z=_finite_or_none(result.z),
            zeros=result.zeros,
            ties=result.ties,
            n_used=result.n_used,
        )
    return _result(
        available=True,
        statistic=_finite_or_none(result.statistic),
        p_value=result.p_value,
        estimate=_finite_or_none(result.pseudo_median),
        ci_lower=_finite_or_none(result.ci_lower),
        ci_upper=_finite_or_none(result.ci_upper),
        ci_method=result.ci_method,
        achieved_confidence_level=result.achieved_confidence_level,
        effect_size=_finite_or_none(result.effect_size),
        method=result.method,
        z=_finite_or_none(result.z),
        zeros=result.zeros,
        ties=result.ties,
        n_used=result.n_used,
        note=result.note,
    )
