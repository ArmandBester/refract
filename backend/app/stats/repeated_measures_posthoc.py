"""Pairwise post-hoc tests for one-way repeated-measures ANOVA.

Rows are subjects (or matched blocks) and each resolved group is one condition
column. All pairs of conditions are compared with paired t tests on aligned
rows, with p-values adjusted across the available comparison family.
"""

from __future__ import annotations

import math

import numpy as np

from app.stats.column_data import ParsedColumn, parse_numeric_column, power_of_two_scale
from app.stats.common import shapiro_wilk
from app.stats.grouping import resolve_grouped_columns
from app.stats.p_adjust import adjust_p_values
from app.stats.repeated_measures_posthoc_checks import build_checks
from app.stats.repeated_measures_posthoc_models import (
    RepeatedMeasuresPosthocAdjustmentResult,
    RepeatedMeasuresPosthocColumn,
    RepeatedMeasuresPosthocComparison,
    RepeatedMeasuresPosthocGroupOption,
    RepeatedMeasuresPosthocGroupSummary,
    RepeatedMeasuresPosthocInput,
    RepeatedMeasuresPosthocInputError,
    RepeatedMeasuresPosthocParams,
    RepeatedMeasuresPosthocResult,
)
from app.stats.repeated_measures_posthoc_summary import summarize_repeated_measures_posthoc
from app.stats.two_group_models import TwoGroupParams
from app.stats.two_group_tests import paired_t

__all__ = [
    "RepeatedMeasuresPosthocColumn",
    "RepeatedMeasuresPosthocInput",
    "RepeatedMeasuresPosthocInputError",
    "RepeatedMeasuresPosthocParams",
    "RepeatedMeasuresPosthocResult",
    "compute_repeated_measures_posthoc",
]


def _finite_or_none(value: float | None) -> float | None:
    if value is None:
        return None
    return value if math.isfinite(value) else None


def _rescale(value: float | None, scale: float) -> float | None:
    if value is None:
        return None
    return _finite_or_none(value * scale)


def _resolve_groups(data: RepeatedMeasuresPosthocInput) -> list[RepeatedMeasuresPosthocGroupOption]:
    if data.kind != "grouped":
        raise RepeatedMeasuresPosthocInputError(
            "Repeated-measures post-hoc tests are supported for Grouped tables only."
        )
    resolved = resolve_grouped_columns(data.columns)
    groups: list[RepeatedMeasuresPosthocGroupOption] = []
    for index, group in enumerate(resolved):
        if len(group.column_indices) != 1:
            raise RepeatedMeasuresPosthocInputError(
                "Repeated-measures post-hoc tests require each group to be one column; "
                f"group '{group.title}' contains {len(group.column_indices)} columns."
            )
        groups.append(
            RepeatedMeasuresPosthocGroupOption(
                group_index=index,
                title=group.title,
                column_index=group.column_indices[0],
            )
        )
    if len(groups) < 2:
        raise RepeatedMeasuresPosthocInputError(
            "At least two groups are required for repeated-measures post-hoc tests."
        )
    return groups


def _group_summary(
    group: RepeatedMeasuresPosthocGroupOption,
    parsed: ParsedColumn,
    scaled_values: np.ndarray,
    scale: float,
) -> RepeatedMeasuresPosthocGroupSummary:
    n = int(scaled_values.size)
    mean = float(np.mean(scaled_values)) * scale if n >= 1 else None
    sd = float(np.std(scaled_values, ddof=1)) * scale if n >= 2 else None
    median = float(np.median(scaled_values)) * scale if n >= 1 else None
    notes: list[str] = []
    if parsed.non_numeric:
        notes.append(f"{parsed.non_numeric} non-numeric or non-finite cell(s) were ignored.")
    return RepeatedMeasuresPosthocGroupSummary(
        group_index=group.group_index,
        title=group.title,
        column_index=group.column_index,
        n=n,
        missing=parsed.missing,
        non_numeric=parsed.non_numeric,
        mean=_finite_or_none(mean),
        sd=_finite_or_none(sd),
        median=_finite_or_none(median),
        normality=shapiro_wilk(scaled_values),
        notes=notes,
    )


def compute_repeated_measures_posthoc(
    data: RepeatedMeasuresPosthocInput, params: RepeatedMeasuresPosthocParams
) -> RepeatedMeasuresPosthocResult:
    """Run paired t post-hoc comparisons for a one-way repeated-measures design."""
    groups = _resolve_groups(data)
    parsed = [parse_numeric_column(data.rows, group.column_index) for group in groups]

    all_values = [value for group in parsed for value in group.values]
    max_absolute = max([abs(value) for value in all_values] + [0.0])
    scale = power_of_two_scale(max_absolute)
    scaled_values = [np.asarray(group.values, dtype=float) / scale for group in parsed]

    summaries = [
        _group_summary(group, parsed_group, scaled, scale)
        for group, parsed_group, scaled in zip(groups, parsed, scaled_values, strict=True)
    ]

    two_group_params = TwoGroupParams(
        test="paired_t",
        alternative=params.alternative,
        confidence_level=params.confidence_level,
        alpha=params.alpha,
    )

    pairs: list[tuple[int, int]] = []
    for index_a in range(len(groups) - 1):
        for index_b in range(index_a + 1, len(groups)):
            pairs.append((index_a, index_b))

    comparisons: list[RepeatedMeasuresPosthocComparison] = []
    for comparison_index, (index_a, index_b) in enumerate(pairs):
        group_a = groups[index_a]
        group_b = groups[index_b]
        values_a = dict(
            zip(parsed[index_a].row_indices, parsed[index_a].values, strict=True)
        )
        values_b = dict(
            zip(parsed[index_b].row_indices, parsed[index_b].values, strict=True)
        )

        x_values: list[float] = []
        y_values: list[float] = []
        for row_index in range(len(data.rows)):
            value_a = values_a.get(row_index)
            value_b = values_b.get(row_index)
            if value_a is not None and value_b is not None:
                x_values.append(value_a)
                y_values.append(value_b)
        n_pairs = len(x_values)
        if n_pairs < 2:
            comparisons.append(
                RepeatedMeasuresPosthocComparison(
                    comparison_index=comparison_index,
                    group_a_index=group_a.group_index,
                    group_b_index=group_b.group_index,
                    group_a_title=group_a.title,
                    group_b_title=group_b.title,
                    available=False,
                    n_pairs=n_pairs,
                    note="Requires at least 2 complete pairs",
                )
            )
            continue

        x_raw = np.asarray(x_values, dtype=float)
        y_raw = np.asarray(y_values, dtype=float)
        differences = (x_raw / scale) - (y_raw / scale)
        test = paired_t(differences, two_group_params)

        comparisons.append(
            RepeatedMeasuresPosthocComparison(
                comparison_index=comparison_index,
                group_a_index=group_a.group_index,
                group_b_index=group_b.group_index,
                group_a_title=group_a.title,
                group_b_title=group_b.title,
                available=test.available,
                n_pairs=n_pairs,
                mean_difference=_rescale(test.estimate, scale),
                ci_lower=_rescale(test.ci_lower, scale),
                ci_upper=_rescale(test.ci_upper, scale),
                statistic=_finite_or_none(test.statistic),
                df=_finite_or_none(test.df),
                p_value=_finite_or_none(test.p_value),
                effect_size=_finite_or_none(test.effect_size),
                note=test.note,
            )
        )

    available_indices: list[int] = []
    p_values: list[float] = []
    for index, comparison in enumerate(comparisons):
        if comparison.available and comparison.p_value is not None:
            available_indices.append(index)
            p_values.append(comparison.p_value)
    adjusted = adjust_p_values(p_values, params.adjustment)

    raw_rejections = 0
    adjusted_rejections = 0
    for comparison in comparisons:
        if comparison.available and comparison.p_value is not None:
            comparison.raw_rejected = comparison.p_value <= params.alpha
            if comparison.raw_rejected:
                raw_rejections += 1
    for index, adjusted_p in zip(available_indices, adjusted, strict=True):
        comparison = comparisons[index]
        comparison.p_adjusted = adjusted_p
        comparison.rejected = adjusted_p <= params.alpha
        if comparison.rejected:
            adjusted_rejections += 1
    for comparison in comparisons:
        if not comparison.available:
            comparison.raw_rejected = None
            comparison.rejected = None

    result = RepeatedMeasuresPosthocResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        groups=groups,
        group_summaries=summaries,
        comparisons=comparisons,
        adjustment=RepeatedMeasuresPosthocAdjustmentResult(
            method=params.adjustment,
            total_comparisons=len(comparisons),
            family_size=len(available_indices),
            raw_rejections=raw_rejections,
            adjusted_rejections=adjusted_rejections,
        ),
        checks=[],
        summary="",
    )
    result.checks = build_checks(result)
    result.summary = summarize_repeated_measures_posthoc(result)
    return result
