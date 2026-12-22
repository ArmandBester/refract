"""Fisher LSD post-hoc comparisons for equal variances.

Column tables treat every column as one group. Grouped tables reuse the
replicate-pooling rules in :mod:`app.stats.grouping`. All pairs use the pooled
within-group variance from a one-way ANOVA, a common degrees of freedom of
``N - k``, and unadjusted two-sided t tests. Confidence intervals use the
unadjusted t critical value for the chosen confidence level. Values are divided
by a power of two before computation so extreme finite data stays finite;
scale-dependent outputs are multiplied back afterwards.
"""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from app.stats.column_data import ParsedColumn, parse_numeric_column, power_of_two_scale
from app.stats.common import bartlett_homogeneity, shapiro_wilk
from app.stats.fisher_lsd_checks import build_checks
from app.stats.fisher_lsd_models import (
    FisherLSDColumn,
    FisherLSDComparison,
    FisherLSDGroupOption,
    FisherLSDGroupSummary,
    FisherLSDInput,
    FisherLSDInputError,
    FisherLSDParams,
    FisherLSDResult,
)
from app.stats.fisher_lsd_summary import summarize_fisher_lsd
from app.stats.grouping import parse_pooled_group, resolve_grouped_columns

__all__ = [
    "FisherLSDColumn",
    "FisherLSDInput",
    "FisherLSDInputError",
    "FisherLSDParams",
    "FisherLSDResult",
    "compute_fisher_lsd",
]

_MISSING_SIZE_NOTE = "Every group requires at least 2 numeric values"
_ZERO_POOLED_VARIANCE_NOTE = (
    "Pooled within-group variance is zero; Fisher LSD comparison is undefined"
)
_NOT_COMPUTABLE_NOTE = "Fisher LSD comparison is not computable for these data"


def _finite_or_none(value: float | None) -> float | None:
    if value is None:
        return None
    return value if math.isfinite(value) else None


def _resolve_groups(data: FisherLSDInput) -> list[FisherLSDGroupOption]:
    raw_groups: list[tuple[str, tuple[int, ...]]]
    if data.kind == "column":
        raw_groups = [
            (column.title.strip() or f"Column {index + 1}", (index,))
            for index, column in enumerate(data.columns)
        ]
    elif data.kind == "grouped":
        raw_groups = [
            (group.title, group.column_indices) for group in resolve_grouped_columns(data.columns)
        ]
    else:
        raise FisherLSDInputError("Fisher LSD is supported for Column and Grouped tables.")
    return [
        FisherLSDGroupOption(
            group_index=index,
            title=title,
            column_indices=list(column_indices),
        )
        for index, (title, column_indices) in enumerate(raw_groups)
    ]


def _parsed_groups(data: FisherLSDInput, groups: list[FisherLSDGroupOption]) -> list[ParsedColumn]:
    parsed: list[ParsedColumn] = []
    for group in groups:
        if len(group.column_indices) == 1:
            parsed.append(parse_numeric_column(data.rows, group.column_indices[0]))
        else:
            parsed.append(parse_pooled_group(data.rows, group.column_indices))
    return parsed


def _group_summary(
    group: FisherLSDGroupOption,
    parsed: ParsedColumn,
    scaled_values: np.ndarray,
    scale: float,
) -> FisherLSDGroupSummary:
    n = int(scaled_values.size)
    mean = float(np.mean(scaled_values)) * scale if n >= 1 else None
    sd = float(np.std(scaled_values, ddof=1)) * scale if n >= 2 else None
    variance = float(np.var(scaled_values, ddof=1)) * scale * scale if n >= 2 else None
    median = float(np.median(scaled_values)) * scale if n >= 1 else None
    notes: list[str] = []
    if parsed.non_numeric:
        notes.append(f"{parsed.non_numeric} non-numeric or non-finite cell(s) were ignored.")
    return FisherLSDGroupSummary(
        group_index=group.group_index,
        title=group.title,
        column_indices=group.column_indices,
        n=n,
        missing=parsed.missing,
        non_numeric=parsed.non_numeric,
        mean=_finite_or_none(mean),
        sd=_finite_or_none(sd),
        variance=_finite_or_none(variance),
        median=_finite_or_none(median),
        normality=shapiro_wilk(scaled_values),
        notes=notes,
    )


def _unavailable_comparison(
    comparison_index: int,
    group_a: FisherLSDGroupOption,
    group_b: FisherLSDGroupOption,
    note: str,
) -> FisherLSDComparison:
    return FisherLSDComparison(
        comparison_index=comparison_index,
        group_a_index=group_a.group_index,
        group_b_index=group_b.group_index,
        group_a_title=group_a.title,
        group_b_title=group_b.title,
        available=False,
        note=note,
    )


def _pairwise_comparison(
    params: FisherLSDParams,
    comparison_index: int,
    index_a: int,
    index_b: int,
    groups: list[FisherLSDGroupOption],
    means: list[float],
    sizes: list[int],
    scale: float,
    mse: float,
    df: float,
    pooled_note: str | None,
) -> FisherLSDComparison:
    group_a = groups[index_a]
    group_b = groups[index_b]
    if pooled_note is not None:
        return _unavailable_comparison(comparison_index, group_a, group_b, pooled_note)

    mean_difference = means[index_a] - means[index_b]
    standard_error = math.sqrt(mse * (1.0 / sizes[index_a] + 1.0 / sizes[index_b]))
    if not math.isfinite(standard_error) or standard_error <= 0.0:
        return _unavailable_comparison(
            comparison_index, group_a, group_b, _ZERO_POOLED_VARIANCE_NOTE
        )

    t_statistic = mean_difference / standard_error
    raw_p = min(1.0, max(0.0, float(2.0 * stats.t.sf(abs(t_statistic), df))))
    t_critical = float(stats.t.isf((1.0 - params.confidence_level) / 2.0, df))
    if not math.isfinite(t_statistic) or not math.isfinite(t_critical) or t_critical <= 0.0:
        return _unavailable_comparison(comparison_index, group_a, group_b, _NOT_COMPUTABLE_NOTE)

    half_width = t_critical * standard_error
    return FisherLSDComparison(
        comparison_index=comparison_index,
        group_a_index=group_a.group_index,
        group_b_index=group_b.group_index,
        group_a_title=group_a.title,
        group_b_title=group_b.title,
        available=True,
        mean_difference=_finite_or_none(mean_difference * scale),
        standard_error=_finite_or_none(standard_error * scale),
        df=_finite_or_none(df),
        t_statistic=_finite_or_none(t_statistic),
        t_critical=_finite_or_none(t_critical),
        p_value=_finite_or_none(raw_p),
        rejected=raw_p <= params.alpha,
        ci_lower=_finite_or_none((mean_difference - half_width) * scale),
        ci_upper=_finite_or_none((mean_difference + half_width) * scale),
    )


def compute_fisher_lsd(data: FisherLSDInput, params: FisherLSDParams) -> FisherLSDResult:
    """Run Fisher LSD all-pairs comparisons for the resolved groups."""
    groups = _resolve_groups(data)
    if len(groups) < 2:
        raise FisherLSDInputError("At least two groups are required for Fisher LSD comparisons.")
    parsed = _parsed_groups(data, groups)
    all_values = [value for group in parsed for value in group.values]
    max_absolute = max([abs(value) for value in all_values] + [0.0])
    scale = power_of_two_scale(max_absolute)
    scaled_values = [np.asarray(group.values, dtype=float) / scale for group in parsed]
    summaries = [
        _group_summary(group, parsed_group, scaled, scale)
        for group, parsed_group, scaled in zip(groups, parsed, scaled_values, strict=True)
    ]
    homogeneity = bartlett_homogeneity(scaled_values)

    k = len(groups)
    sizes = [int(values.size) for values in scaled_values]
    missing_size_note = _MISSING_SIZE_NOTE if any(size < 2 for size in sizes) else None
    means: list[float] = []
    variances: list[float] = []
    total_df = 0
    pooled_note: str | None = missing_size_note
    mse = 0.0
    df = float(sum(sizes) - k)
    if missing_size_note is None:
        means = [float(np.mean(values)) for values in scaled_values]
        variances = [float(np.var(values, ddof=1)) for values in scaled_values]
        total_df = sum(size - 1 for size in sizes)
        if total_df > 0:
            mse = (
                sum((size - 1) * variance for size, variance in zip(sizes, variances, strict=True))
                / total_df
            )
        if not math.isfinite(mse) or mse <= 0.0 or total_df <= 0:
            pooled_note = _ZERO_POOLED_VARIANCE_NOTE

    pairs = [(index_a, index_b) for index_a in range(k - 1) for index_b in range(index_a + 1, k)]
    comparisons = [
        _pairwise_comparison(
            params,
            comparison_index,
            index_a,
            index_b,
            groups,
            means,
            sizes,
            scale,
            mse,
            df,
            pooled_note,
        )
        for comparison_index, (index_a, index_b) in enumerate(pairs)
    ]
    result = FisherLSDResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        groups=groups,
        group_summaries=summaries,
        homogeneity=homogeneity,
        comparisons=comparisons,
        checks=[],
        summary="",
    )
    result.checks = build_checks(result)
    result.summary = summarize_fisher_lsd(result)
    return result
