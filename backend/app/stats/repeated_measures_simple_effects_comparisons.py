"""Pairwise simple-effect comparisons for mixed repeated-measures designs.

With ``error_term='separate'`` (default), within each Factor A group every pair
of Factor B levels uses a two-sided paired t test on the within-subject
differences (matching base R ``t.test(x, y, paired = TRUE)``), and at each
Factor B level every pair of Factor A groups uses a two-sided equal-variance t
test (matching base R ``t.test(x, y, var.equal = TRUE)``).

With ``error_term='pooled'``, paired comparisons use the pooled within-subject
residual error term and unpaired comparisons use the combined pooled
within-cells error term from the mixed ANOVA ``aov(y ~ A * B + Error(subject))``.
P-values are adjusted within each simple-effect family: one family per Factor A
group for paired comparisons and one family per Factor B level for unpaired
comparisons.
"""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from app.stats.p_adjust import adjust_p_values
from app.stats.posthoc import finite_or_none, hedges_g_effect, noncentral_t_interval
from app.stats.repeated_measures_simple_effects_models import (
    BetweenComparison,
    RepeatedMeasuresSimpleEffectsParams,
    SimpleEffectAdjustment,
    WithinComparison,
)
from app.stats.repeated_measures_simple_effects_pooled import PooledErrorTerms
from app.stats.two_group_models import TwoGroupParams
from app.stats.two_group_tests import paired_t, unpaired_t

__all__ = [
    "compute_between_comparisons",
    "compute_within_comparisons",
]


def _rescale(value: float | None, scale: float) -> float | None:
    if value is None:
        return None
    return finite_or_none(value * scale)


def _adjust_family(p_values: list[float], adjustment: SimpleEffectAdjustment) -> list[float]:
    if adjustment == "none":
        return list(p_values)
    return adjust_p_values(p_values, adjustment)


def _clamped_probability(value: float) -> float:
    return min(1.0, max(0.0, value))


def _critical_t(df: float, confidence_level: float) -> float:
    return float(stats.t.ppf(1.0 - (1.0 - confidence_level) / 2.0, df))


def _pooled_within_note(pooled: PooledErrorTerms) -> str:
    if pooled.df_within <= 0:
        return "The pooled within-subject error term has zero degrees of freedom"
    return "Pooled within-subject error variance is zero; the t statistic is undefined"


def _pooled_between_note(pooled: PooledErrorTerms) -> str:
    if pooled.df_between <= 0:
        return "The pooled between-subjects error term has zero degrees of freedom"
    return "Pooled error variance is zero; the t statistic is undefined"


def compute_within_comparisons(
    scaled_groups: list[np.ndarray],
    factor_a_levels: list[str],
    factor_b_levels: list[str],
    params: RepeatedMeasuresSimpleEffectsParams,
    scale: float,
    pooled: PooledErrorTerms | None = None,
) -> list[WithinComparison]:
    """Compare Factor B levels within each Factor A group (paired t tests)."""
    comparisons: list[WithinComparison] = []
    b = len(factor_b_levels)
    for group_index, values in enumerate(scaled_groups):
        n = int(values.shape[0])
        group_items: list[WithinComparison] = []
        for a_index in range(b - 1):
            for b_index in range(a_index + 1, b):
                available = False
                note: str | None = None
                mean_difference: float | None = None
                ci_lower: float | None = None
                ci_upper: float | None = None
                statistic: float | None = None
                df: float | None = None
                p_value: float | None = None
                effect_size: float | None = None
                effect_lower: float | None = None
                effect_upper: float | None = None
                if n < 2:
                    note = "Requires at least 2 complete pairs"
                elif pooled is not None:
                    ms_within = pooled.ms_within
                    if ms_within is None:
                        note = _pooled_within_note(pooled)
                    else:
                        diff_scaled = float(
                            np.mean(values[:, a_index]) - np.mean(values[:, b_index])
                        )
                        se = math.sqrt(2.0 * ms_within / n)
                        if not math.isfinite(se) or se <= 0.0:
                            note = "The pooled-error paired t test is not computable for these data"
                        else:
                            t_stat = diff_scaled / se
                            if not math.isfinite(t_stat):
                                note = (
                                    "The pooled-error paired t test is not computable "
                                    "for these data"
                                )
                            else:
                                available = True
                                df = float(pooled.df_within)
                                crit = _critical_t(df, params.confidence_level)
                                mean_difference = _rescale(diff_scaled, scale)
                                ci_lower = _rescale(diff_scaled - crit * se, scale)
                                ci_upper = _rescale(diff_scaled + crit * se, scale)
                                statistic = finite_or_none(t_stat)
                                p_value = _clamped_probability(
                                    2.0 * float(stats.t.sf(abs(t_stat), df))
                                )
                                effect_size = finite_or_none(
                                    diff_scaled / math.sqrt(2.0 * ms_within)
                                )
                                ncp_lower, ncp_upper = noncentral_t_interval(
                                    t_stat, df, params.confidence_level
                                )
                                root_n = math.sqrt(n)
                                effect_lower = finite_or_none(
                                    ncp_lower / root_n if ncp_lower is not None else None
                                )
                                effect_upper = finite_or_none(
                                    ncp_upper / root_n if ncp_upper is not None else None
                                )
                else:
                    test_params = TwoGroupParams(
                        test="paired_t",
                        alternative="two-sided",
                        confidence_level=params.confidence_level,
                        alpha=params.alpha,
                    )
                    test = paired_t(values[:, a_index] - values[:, b_index], test_params)
                    if not test.available:
                        note = test.note or "Paired t test is not computable"
                    else:
                        available = True
                        mean_difference = _rescale(test.estimate, scale)
                        ci_lower = _rescale(test.ci_lower, scale)
                        ci_upper = _rescale(test.ci_upper, scale)
                        statistic = finite_or_none(test.statistic)
                        df = finite_or_none(test.df)
                        p_value = test.p_value
                        effect_size = finite_or_none(test.effect_size)
                        if test.statistic is not None and test.df is not None:
                            ncp_lower, ncp_upper = noncentral_t_interval(
                                test.statistic, test.df, params.confidence_level
                            )
                            root_n = math.sqrt(n)
                            effect_lower = finite_or_none(
                                ncp_lower / root_n if ncp_lower is not None else None
                            )
                            effect_upper = finite_or_none(
                                ncp_upper / root_n if ncp_upper is not None else None
                            )
                group_items.append(
                    WithinComparison(
                        factor_a_index=group_index,
                        factor_a_level=factor_a_levels[group_index],
                        factor_b_a_index=a_index,
                        factor_b_b_index=b_index,
                        factor_b_a_level=factor_b_levels[a_index],
                        factor_b_b_level=factor_b_levels[b_index],
                        available=available,
                        n_pairs=n,
                        mean_difference=mean_difference,
                        ci_lower=ci_lower,
                        ci_upper=ci_upper,
                        statistic=statistic,
                        df=df,
                        p_value=p_value,
                        effect_size=effect_size,
                        effect_size_ci_lower=effect_lower,
                        effect_size_ci_upper=effect_upper,
                        note=note,
                    )
                )

        indices: list[int] = []
        raw: list[float] = []
        for index, item in enumerate(group_items):
            if item.available and item.p_value is not None:
                indices.append(index)
                raw.append(item.p_value)
        adjusted = _adjust_family(raw, params.adjustment)
        for index, adjusted_p in zip(indices, adjusted, strict=True):
            group_items[index].p_adjusted = adjusted_p
            group_items[index].rejected = adjusted_p <= params.alpha
        comparisons.extend(group_items)
    return comparisons


def compute_between_comparisons(
    scaled_groups: list[np.ndarray],
    factor_a_levels: list[str],
    factor_b_levels: list[str],
    params: RepeatedMeasuresSimpleEffectsParams,
    scale: float,
    pooled: PooledErrorTerms | None = None,
) -> list[BetweenComparison]:
    """Compare Factor A groups at each Factor B level (equal-variance t tests)."""
    comparisons: list[BetweenComparison] = []
    a = len(factor_a_levels)
    b = len(factor_b_levels)
    for b_index in range(b):
        family: list[BetweenComparison] = []
        for a_index in range(a - 1):
            for other_index in range(a_index + 1, a):
                x = scaled_groups[a_index][:, b_index]
                y = scaled_groups[other_index][:, b_index]
                n_a = int(x.size)
                n_b = int(y.size)
                available = False
                note: str | None = None
                mean_difference: float | None = None
                ci_lower: float | None = None
                ci_upper: float | None = None
                statistic: float | None = None
                df: float | None = None
                p_value: float | None = None
                effect_size: float | None = None
                effect_lower: float | None = None
                effect_upper: float | None = None
                if pooled is not None:
                    ms_between = pooled.ms_between
                    if ms_between is None:
                        note = _pooled_between_note(pooled)
                    else:
                        diff_scaled = float(np.mean(x)) - float(np.mean(y))
                        se = math.sqrt(ms_between * (1.0 / n_a + 1.0 / n_b))
                        if not math.isfinite(se) or se <= 0.0:
                            note = "The pooled-error t test is not computable for these data"
                        else:
                            t_stat = diff_scaled / se
                            if not math.isfinite(t_stat):
                                note = "The pooled-error t test is not computable for these data"
                            else:
                                available = True
                                df = float(pooled.df_between)
                                crit = _critical_t(df, params.confidence_level)
                                mean_difference = _rescale(diff_scaled, scale)
                                ci_lower = _rescale(diff_scaled - crit * se, scale)
                                ci_upper = _rescale(diff_scaled + crit * se, scale)
                                statistic = finite_or_none(t_stat)
                                p_value = _clamped_probability(
                                    2.0 * float(stats.t.sf(abs(t_stat), df))
                                )
                                correction = 1.0 - 3.0 / (4.0 * df - 1.0)
                                d_value = diff_scaled / math.sqrt(ms_between)
                                effect_size = finite_or_none(d_value * correction)
                                n_eff = n_a * n_b / (n_a + n_b)
                                ncp_lower, ncp_upper = noncentral_t_interval(
                                    t_stat, df, params.confidence_level
                                )
                                root_neff = math.sqrt(n_eff)
                                effect_lower = finite_or_none(
                                    ncp_lower / root_neff * correction
                                    if ncp_lower is not None
                                    else None
                                )
                                effect_upper = finite_or_none(
                                    ncp_upper / root_neff * correction
                                    if ncp_upper is not None
                                    else None
                                )
                elif n_a < 2 or n_b < 2:
                    note = "Requires at least 2 complete subjects in each Factor A group"
                else:
                    test_params = TwoGroupParams(
                        test="student_t",
                        alternative="two-sided",
                        confidence_level=params.confidence_level,
                        alpha=params.alpha,
                    )
                    test = unpaired_t(x, y, test_params)
                    if not test.available:
                        note = test.note or "Unpaired t test is not computable"
                    else:
                        available = True
                        mean_difference = _rescale(test.estimate, scale)
                        ci_lower = _rescale(test.ci_lower, scale)
                        ci_upper = _rescale(test.ci_upper, scale)
                        statistic = finite_or_none(test.statistic)
                        df = finite_or_none(test.df)
                        p_value = test.p_value
                        mean_difference_scaled = float(np.mean(x)) - float(np.mean(y))
                        effect_size, effect_lower, effect_upper = hedges_g_effect(
                            mean_difference_scaled,
                            n_a,
                            n_b,
                            float(np.var(x, ddof=1)),
                            float(np.var(y, ddof=1)),
                            params.confidence_level,
                        )
                family.append(
                    BetweenComparison(
                        factor_b_index=b_index,
                        factor_b_level=factor_b_levels[b_index],
                        factor_a_a_index=a_index,
                        factor_a_b_index=other_index,
                        factor_a_a_level=factor_a_levels[a_index],
                        factor_a_b_level=factor_a_levels[other_index],
                        available=available,
                        n_a=n_a,
                        n_b=n_b,
                        mean_difference=mean_difference,
                        ci_lower=ci_lower,
                        ci_upper=ci_upper,
                        statistic=statistic,
                        df=df,
                        p_value=p_value,
                        effect_size=effect_size,
                        effect_size_ci_lower=effect_lower,
                        effect_size_ci_upper=effect_upper,
                        note=note,
                    )
                )

        indices: list[int] = []
        raw: list[float] = []
        for index, item in enumerate(family):
            if item.available and item.p_value is not None:
                indices.append(index)
                raw.append(item.p_value)
        adjusted = _adjust_family(raw, params.adjustment)
        for index, adjusted_p in zip(indices, adjusted, strict=True):
            family[index].p_adjusted = adjusted_p
            family[index].rejected = adjusted_p <= params.alpha
        comparisons.extend(family)
    return comparisons
