"""Tukey HSD post-hoc comparisons following an ordinary one-way ANOVA.

Column tables treat every column as one group. Grouped tables reuse the
replicate-pooling rules in :mod:`app.stats.grouping`. All pairwise comparisons
use the pooled within-group mean square (equal-variance ANOVA), the
Tukey-Kramer standard error for unequal sample sizes, the studentized range
distribution for simultaneous p-values and confidence intervals, and an
explicit family-wise coverage level. Values are divided by a power of two
before computation so extreme finite data stays finite; scale-dependent
outputs are multiplied back afterwards.
"""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from app.stats.common import bartlett_homogeneity
from app.stats.posthoc import (
    build_group_summaries,
    finite_or_none,
    hedges_g_effect,
    parse_groups,
    resolve_groups,
    scale_groups,
)
from app.stats.tukey_hsd_checks import build_checks
from app.stats.tukey_hsd_models import (
    TukeyHsdAnova,
    TukeyHsdColumn,
    TukeyHsdComparison,
    TukeyHsdGroupOption,
    TukeyHsdGroupSummary,
    TukeyHsdInput,
    TukeyHsdInputError,
    TukeyHsdParams,
    TukeyHsdResult,
)
from app.stats.tukey_hsd_summary import summarize_tukey_hsd

__all__ = [
    "TukeyHsdColumn",
    "TukeyHsdInput",
    "TukeyHsdInputError",
    "TukeyHsdParams",
    "TukeyHsdResult",
    "compute_tukey_hsd",
]


def _unavailable_comparison(
    comparison_index: int,
    group_a: TukeyHsdGroupOption,
    group_b: TukeyHsdGroupOption,
    note: str,
) -> TukeyHsdComparison:
    return TukeyHsdComparison(
        comparison_index=comparison_index,
        group_a_index=group_a.group_index,
        group_b_index=group_b.group_index,
        group_a_title=group_a.title,
        group_b_title=group_b.title,
        available=False,
        note=note,
    )


def compute_tukey_hsd(data: TukeyHsdInput, params: TukeyHsdParams) -> TukeyHsdResult:
    """Run Tukey HSD all-pairs comparisons for the resolved groups."""
    groups = resolve_groups(
        data.kind, data.columns, TukeyHsdGroupOption, "Tukey HSD", TukeyHsdInputError
    )
    if len(groups) < 2:
        raise TukeyHsdInputError("At least two groups are required for Tukey HSD comparisons.")
    parsed = parse_groups(data.rows, groups)
    scaled_values, scale = scale_groups(parsed)
    summaries = build_group_summaries(TukeyHsdGroupSummary, groups, parsed, scaled_values, scale)
    homogeneity = bartlett_homogeneity(scaled_values)

    k = len(groups)
    sizes = [int(values.size) for values in scaled_values]
    total_n = sum(sizes)
    df = total_n - k
    note: str | None = None
    mse: float | None = None
    q_critical: float | None = None
    means: list[float] = []
    variances: list[float] = []
    if any(size < 2 for size in sizes):
        note = "Every group requires at least 2 numeric values"
    else:
        means = [float(np.mean(values)) for values in scaled_values]
        variances = [float(np.var(values, ddof=1)) for values in scaled_values]
        ss_within = sum(
            float(np.sum((values - mean) ** 2))
            for values, mean in zip(scaled_values, means, strict=True)
        )
        mse = ss_within / df
        q_critical = float(stats.studentized_range.isf(1.0 - params.confidence_level, k, df))
        if not math.isfinite(mse) or mse <= 0.0:
            note = "Within-group variance is zero; Tukey HSD is undefined"
        elif not math.isfinite(q_critical) or q_critical <= 0.0:
            note = "Tukey HSD critical value is not computable for these data"
        if note is not None:
            mse = None
            q_critical = None

    pairs = [(index_a, index_b) for index_a in range(k - 1) for index_b in range(index_a + 1, k)]
    comparisons: list[TukeyHsdComparison] = []
    for comparison_index, (index_a, index_b) in enumerate(pairs):
        group_a = groups[index_a]
        group_b = groups[index_b]
        if note is not None:
            comparisons.append(_unavailable_comparison(comparison_index, group_a, group_b, note))
            continue
        assert mse is not None and q_critical is not None
        mean_difference = means[index_a] - means[index_b]
        standard_error = math.sqrt(mse / 2.0 * (1.0 / sizes[index_a] + 1.0 / sizes[index_b]))
        q_statistic = abs(mean_difference) / standard_error
        p_value = min(1.0, max(0.0, float(stats.studentized_range.sf(q_statistic, k, df))))
        half_width = q_critical * standard_error
        g, g_lower, g_upper = hedges_g_effect(
            mean_difference,
            sizes[index_a],
            sizes[index_b],
            variances[index_a],
            variances[index_b],
            params.confidence_level,
        )
        comparisons.append(
            TukeyHsdComparison(
                comparison_index=comparison_index,
                group_a_index=group_a.group_index,
                group_b_index=group_b.group_index,
                group_a_title=group_a.title,
                group_b_title=group_b.title,
                available=True,
                mean_difference=finite_or_none(mean_difference * scale),
                standard_error=finite_or_none(standard_error * scale),
                q_statistic=finite_or_none(q_statistic),
                p_value=finite_or_none(p_value),
                rejected=p_value <= params.alpha,
                ci_lower=finite_or_none((mean_difference - half_width) * scale),
                ci_upper=finite_or_none((mean_difference + half_width) * scale),
                effect_size=g,
                effect_size_ci_lower=g_lower,
                effect_size_ci_upper=g_upper,
            )
        )
    anova = TukeyHsdAnova(
        available=note is None,
        mse=finite_or_none(mse * scale * scale) if mse is not None else None,
        df=df if note is None else None,
        q_critical=finite_or_none(q_critical),
        total_n=total_n,
        num_groups=k,
        note=note,
    )
    result = TukeyHsdResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        groups=groups,
        group_summaries=summaries,
        anova=anova,
        homogeneity=homogeneity,
        comparisons=comparisons,
        checks=[],
        summary="",
    )
    result.checks = build_checks(result)
    result.summary = summarize_tukey_hsd(result)
    return result
