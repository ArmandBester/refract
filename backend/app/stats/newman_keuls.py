"""Newman-Keuls post-hoc comparisons following an ordinary one-way ANOVA.

Column tables treat every column as one group. Grouped tables reuse the
replicate-pooling rules in :mod:`app.stats.grouping`. All pairwise comparisons
use the pooled within-group mean square (equal-variance ANOVA), the
Newman-Keuls post-hoc comparisons following an ordinary one-way ANOVA.
distribution for simultaneous p-values and confidence intervals, and an
explicit family-wise coverage level. Values are divided by a power of two
before computation so extreme finite data stays finite; scale-dependent
outputs are multiplied back afterwards.
"""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from app.stats.column_data import ParsedColumn, parse_numeric_column, power_of_two_scale
from app.stats.common import bartlett_homogeneity, shapiro_wilk
from app.stats.grouping import parse_pooled_group, resolve_grouped_columns
from app.stats.newman_keuls_checks import build_checks
from app.stats.newman_keuls_models import (
    NewmanKeulsAnova,
    NewmanKeulsColumn,
    NewmanKeulsComparison,
    NewmanKeulsGroupOption,
    NewmanKeulsGroupSummary,
    NewmanKeulsInput,
    NewmanKeulsInputError,
    NewmanKeulsParams,
    NewmanKeulsResult,
)
from app.stats.newman_keuls_summary import summarize_newman_keuls

__all__ = [
    "NewmanKeulsColumn",
    "NewmanKeulsInput",
    "NewmanKeulsInputError",
    "NewmanKeulsParams",
    "NewmanKeulsResult",
    "compute_newman_keuls",
]


def _finite_or_none(value: float | None) -> float | None:
    if value is None:
        return None
    return value if math.isfinite(value) else None


def _resolve_groups(data: NewmanKeulsInput) -> list[NewmanKeulsGroupOption]:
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
        raise NewmanKeulsInputError("Newman-Keuls is supported for Column and Grouped tables.")
    return [
        NewmanKeulsGroupOption(
            group_index=index,
            title=title,
            column_indices=list(column_indices),
        )
        for index, (title, column_indices) in enumerate(raw_groups)
    ]


def _parsed_groups(
    data: NewmanKeulsInput, groups: list[NewmanKeulsGroupOption]
) -> list[ParsedColumn]:
    parsed: list[ParsedColumn] = []
    for group in groups:
        if len(group.column_indices) == 1:
            parsed.append(parse_numeric_column(data.rows, group.column_indices[0]))
        else:
            parsed.append(parse_pooled_group(data.rows, group.column_indices))
    return parsed


def _group_summary(
    group: NewmanKeulsGroupOption,
    parsed: ParsedColumn,
    scaled_values: np.ndarray,
    scale: float,
) -> NewmanKeulsGroupSummary:
    n = int(scaled_values.size)
    mean = float(np.mean(scaled_values)) * scale if n >= 1 else None
    sd = float(np.std(scaled_values, ddof=1)) * scale if n >= 2 else None
    median = float(np.median(scaled_values)) * scale if n >= 1 else None
    notes: list[str] = []
    if parsed.non_numeric:
        notes.append(f"{parsed.non_numeric} non-numeric or non-finite cell(s) were ignored.")
    return NewmanKeulsGroupSummary(
        group_index=group.group_index,
        title=group.title,
        column_indices=group.column_indices,
        n=n,
        missing=parsed.missing,
        non_numeric=parsed.non_numeric,
        mean=_finite_or_none(mean),
        sd=_finite_or_none(sd),
        median=_finite_or_none(median),
        normality=shapiro_wilk(scaled_values),
        notes=notes,
    )


def _unavailable_comparison(
    comparison_index: int,
    group_a: NewmanKeulsGroupOption,
    group_b: NewmanKeulsGroupOption,
    note: str,
) -> NewmanKeulsComparison:
    return NewmanKeulsComparison(
        comparison_index=comparison_index,
        group_a_index=group_a.group_index,
        group_b_index=group_b.group_index,
        group_a_title=group_a.title,
        group_b_title=group_b.title,
        available=False,
        note=note,
    )


def compute_newman_keuls(data: NewmanKeulsInput, params: NewmanKeulsParams) -> NewmanKeulsResult:
    """Run Newman-Keuls all-pairs comparisons for the resolved groups."""
    groups = _resolve_groups(data)
    if len(groups) < 2:
        raise NewmanKeulsInputError(
            "At least two groups are required for Newman-Keuls comparisons."
        )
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
    total_n = sum(sizes)
    df = total_n - k
    note: str | None = None
    mse: float | None = None
    q_critical: float | None = None
    means: list[float] = []
    sdtdif: float | None = None
    if any(size < 2 for size in sizes):
        note = "Every group requires at least 2 numeric values"
    else:
        means = [float(np.mean(values)) for values in scaled_values]
        ss_within = sum(
            float(np.sum((values - mean) ** 2))
            for values, mean in zip(scaled_values, means, strict=True)
        )
        mse = ss_within / df
        if not math.isfinite(mse) or mse <= 0.0:
            note = "Within-group variance is zero; Newman-Keuls is undefined"
            mse = None
        else:
            q_critical = float(stats.studentized_range.isf(1.0 - params.confidence_level, k, df))
            if not math.isfinite(q_critical) or q_critical <= 0.0:
                note = "Newman-Keuls critical value is not computable for these data"
                q_critical = None
                mse = None
            else:
                unique_sizes = set(sizes)
                if len(unique_sizes) == 1:
                    sdtdif = math.sqrt(mse / unique_sizes.pop())
                else:
                    harmonic = 1.0 / sum(1.0 / size for size in sizes) * len(sizes)
                    sdtdif = math.sqrt(mse / harmonic)

    # Ordindex: position of each group mean in decreasing order
    ord_index: list[int] = []
    if means:
        order_desc = sorted(range(k), key=lambda i: means[i], reverse=True)
        ord_index = [0] * k
        for position, group_index in enumerate(order_desc):
            ord_index[group_index] = position

    pairs = [(index_a, index_b) for index_a in range(k - 1) for index_b in range(index_a + 1, k)]
    comparisons: list[NewmanKeulsComparison] = []
    for comparison_index, (index_a, index_b) in enumerate(pairs):
        group_a = groups[index_a]
        group_b = groups[index_b]
        if note is not None:
            comparisons.append(_unavailable_comparison(comparison_index, group_a, group_b, note))
            continue
        assert mse is not None and sdtdif is not None
        mean_difference = means[index_a] - means[index_b]
        span = abs(ord_index[index_a] - ord_index[index_b]) + 1
        q_statistic = abs(mean_difference) / sdtdif
        p_value = min(1.0, max(0.0, float(stats.studentized_range.sf(q_statistic, span, df))))
        span_critical = float(stats.studentized_range.isf(1.0 - params.confidence_level, span, df))
        half_width = span_critical * sdtdif
        comparisons.append(
            NewmanKeulsComparison(
                comparison_index=comparison_index,
                group_a_index=group_a.group_index,
                group_b_index=group_b.group_index,
                group_a_title=group_a.title,
                group_b_title=group_b.title,
                available=True,
                mean_difference=_finite_or_none(mean_difference * scale),
                standard_error=_finite_or_none(sdtdif * scale),
                q_statistic=_finite_or_none(q_statistic),
                p_value=_finite_or_none(p_value),
                rejected=p_value <= params.alpha,
                ci_lower=_finite_or_none((mean_difference - half_width) * scale),
                ci_upper=_finite_or_none((mean_difference + half_width) * scale),
            )
        )

    anova = NewmanKeulsAnova(
        available=note is None,
        mse=_finite_or_none(mse * scale * scale) if mse is not None else None,
        df=df if note is None else None,
        q_critical=_finite_or_none(q_critical),
        total_n=total_n,
        num_groups=k,
        note=note,
    )
    result = NewmanKeulsResult(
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
    result.summary = summarize_newman_keuls(result)
    return result
