"""Pairwise simple-effect comparisons for mixed repeated-measures designs.

Within each Factor A group, every pair of Factor B levels is compared with a
two-sided paired t test on the within-subject differences (matching base R
``t.test(x, y, paired = TRUE)``). At each Factor B level, every pair of Factor A
groups is compared with a two-sided equal-variance t test (matching base R
``t.test(x, y, var.equal = TRUE)``). P-values are adjusted within each
simple-effect family: one family per Factor A group for the paired comparisons
and one family per Factor B level for the unpaired comparisons.
"""

from __future__ import annotations

import math

import numpy as np

from app.stats.p_adjust import adjust_p_values
from app.stats.posthoc import finite_or_none, hedges_g_effect, noncentral_t_interval
from app.stats.repeated_measures_simple_effects_models import (
    BetweenComparison,
    RepeatedMeasuresSimpleEffectsParams,
    SimpleEffectAdjustment,
    WithinComparison,
)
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


def compute_within_comparisons(
    scaled_groups: list[np.ndarray],
    factor_a_levels: list[str],
    factor_b_levels: list[str],
    params: RepeatedMeasuresSimpleEffectsParams,
    scale: float,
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
                if n_a < 2 or n_b < 2:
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
