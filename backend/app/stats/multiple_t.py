"""Multiple unpaired t tests across groups with multiple-comparison adjustment.

Column tables treat every column as one group. Grouped tables reuse the
replicate-pooling rules in :mod:`app.stats.grouping`: columns sharing a
non-blank group header form one group, and each ungrouped column is its own
group. Comparisons use the validated Student/Welch engine from
:mod:`app.stats.two_group_tests`; unavailable comparisons (too few values or
zero pooled standard error) are reported with a note and excluded from the
multiple-comparison family.
"""

from __future__ import annotations

import math
import warnings

import numpy as np
from scipy import stats

from app.stats.column_data import ParsedColumn, parse_numeric_column, power_of_two_scale
from app.stats.common import NormalityTest
from app.stats.grouping import parse_pooled_group, resolve_grouped_columns
from app.stats.multiple_t_adjust import adjust_p_values
from app.stats.multiple_t_checks import build_checks
from app.stats.multiple_t_models import (
    MultipleTAdjustmentResult,
    MultipleTColumn,
    MultipleTComparison,
    MultipleTGroupOption,
    MultipleTGroupSummary,
    MultipleTInput,
    MultipleTInputError,
    MultipleTParams,
    MultipleTResult,
)
from app.stats.multiple_t_summary import summarize_multiple_t
from app.stats.two_group_models import TwoGroupParams
from app.stats.two_group_tests import unpaired_t

__all__ = [
    "MultipleTColumn",
    "MultipleTInput",
    "MultipleTInputError",
    "MultipleTParams",
    "MultipleTResult",
    "compute_multiple_t",
]


def _finite_or_none(value: float | None) -> float | None:
    if value is None:
        return None
    return value if math.isfinite(value) else None


def _rescale(value: float | None, scale: float) -> float | None:
    if value is None:
        return None
    return _finite_or_none(value * scale)


def _normality(values: np.ndarray) -> NormalityTest:
    n = values.size
    if n < 3:
        return NormalityTest(available=False, note="Requires at least 3 numeric values")
    if float(np.std(values, ddof=1)) == 0:
        return NormalityTest(
            available=False,
            note="All values are identical; normality test is not meaningful",
        )
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        try:
            result = stats.shapiro(values)
        except ValueError:
            return NormalityTest(available=False, note="Shapiro-Wilk is not computable")
    statistic = float(result.statistic)
    p_value = float(result.pvalue)
    if not (math.isfinite(statistic) and math.isfinite(p_value)):
        return NormalityTest(available=False, note="Shapiro-Wilk is not computable")
    return NormalityTest(
        available=True,
        statistic=statistic,
        p_value=min(1.0, max(0.0, p_value)),
    )


def _resolve_groups(data: MultipleTInput) -> list[MultipleTGroupOption]:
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
        raise MultipleTInputError("Multiple t tests are supported for Column and Grouped tables.")
    return [
        MultipleTGroupOption(
            group_index=index,
            title=title,
            column_indices=list(column_indices),
        )
        for index, (title, column_indices) in enumerate(raw_groups)
    ]


def _parsed_groups(data: MultipleTInput, groups: list[MultipleTGroupOption]) -> list[ParsedColumn]:
    parsed: list[ParsedColumn] = []
    for group in groups:
        if len(group.column_indices) == 1:
            parsed.append(parse_numeric_column(data.rows, group.column_indices[0]))
        else:
            parsed.append(parse_pooled_group(data.rows, group.column_indices))
    return parsed


def _group_summary(
    group: MultipleTGroupOption,
    parsed: ParsedColumn,
    scaled_values: np.ndarray,
    scale: float,
) -> MultipleTGroupSummary:
    n = int(scaled_values.size)
    mean = float(np.mean(scaled_values)) * scale if n >= 1 else None
    sd = float(np.std(scaled_values, ddof=1)) * scale if n >= 2 else None
    median = float(np.median(scaled_values)) * scale if n >= 1 else None
    notes: list[str] = []
    if parsed.non_numeric:
        notes.append(f"{parsed.non_numeric} non-numeric or non-finite cell(s) were ignored.")
    return MultipleTGroupSummary(
        group_index=group.group_index,
        title=group.title,
        column_indices=group.column_indices,
        n=n,
        missing=parsed.missing,
        non_numeric=parsed.non_numeric,
        mean=_finite_or_none(mean),
        sd=_finite_or_none(sd),
        median=_finite_or_none(median),
        normality=_normality(scaled_values),
        notes=notes,
    )


def _comparison_pairs(group_count: int, params: MultipleTParams) -> list[tuple[int, int]]:
    if params.comparison_mode == "all_pairs":
        pairs: list[tuple[int, int]] = []
        for index_a in range(group_count - 1):
            for index_b in range(index_a + 1, group_count):
                pairs.append((index_a, index_b))
        return pairs
    return [
        (index, params.control_group)
        for index in range(group_count)
        if index != params.control_group
    ]


def _run_comparison(
    comparison_index: int,
    pair: tuple[int, int],
    groups: list[MultipleTGroupOption],
    scaled_values: list[np.ndarray],
    params: MultipleTParams,
    scale: float,
) -> MultipleTComparison:
    index_a, index_b = pair
    group_a = groups[index_a]
    group_b = groups[index_b]
    two_group_params = TwoGroupParams(
        test=params.test,
        alternative=params.alternative,
        confidence_level=params.confidence_level,
        alpha=params.alpha,
    )
    test = unpaired_t(
        scaled_values[index_a],
        scaled_values[index_b],
        two_group_params,
    )
    return MultipleTComparison(
        comparison_index=comparison_index,
        group_a_index=group_a.group_index,
        group_b_index=group_b.group_index,
        group_a_title=group_a.title,
        group_b_title=group_b.title,
        available=test.available,
        statistic=_finite_or_none(test.statistic),
        df=_finite_or_none(test.df),
        p_value=_finite_or_none(test.p_value),
        estimate=_rescale(test.estimate, scale),
        ci_lower=_rescale(test.ci_lower, scale),
        ci_upper=_rescale(test.ci_upper, scale),
        effect_size=_finite_or_none(test.effect_size),
        note=test.note,
    )


def _apply_adjustment(
    comparisons: list[MultipleTComparison], params: MultipleTParams
) -> MultipleTAdjustmentResult:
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
        comparison.adjusted_p_value = adjusted_p
        comparison.rejected = adjusted_p <= params.alpha
        if comparison.rejected:
            adjusted_rejections += 1
    return MultipleTAdjustmentResult(
        method=params.adjustment,
        total_comparisons=len(comparisons),
        family_size=len(available_indices),
        raw_rejections=raw_rejections,
        adjusted_rejections=adjusted_rejections,
    )


def compute_multiple_t(data: MultipleTInput, params: MultipleTParams) -> MultipleTResult:
    """Run unpaired Student/Welch t tests for the selected comparisons."""
    groups = _resolve_groups(data)
    if len(groups) < 2:
        raise MultipleTInputError("At least two groups are required for multiple t tests.")
    if params.control_group >= len(groups):
        raise MultipleTInputError(
            f"control_group = {params.control_group} is out of range; "
            f"this table has {len(groups)} groups."
        )
    pairs = _comparison_pairs(len(groups), params)
    parsed = _parsed_groups(data, groups)
    all_values = [value for group in parsed for value in group.values]
    max_absolute = max([abs(value) for value in all_values] + [0.0])
    scale = power_of_two_scale(max_absolute)
    scaled_values = [np.asarray(group.values, dtype=float) / scale for group in parsed]
    summaries = [
        _group_summary(group, parsed_group, scaled, scale)
        for group, parsed_group, scaled in zip(groups, parsed, scaled_values, strict=True)
    ]
    comparisons = [
        _run_comparison(index, pair, groups, scaled_values, params, scale)
        for index, pair in enumerate(pairs)
    ]
    adjustment = _apply_adjustment(comparisons, params)
    result = MultipleTResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        groups=groups,
        group_summaries=summaries,
        comparisons=comparisons,
        adjustment=adjustment,
        checks=[],
        summary="",
    )
    result.checks = build_checks(result)
    result.summary = summarize_multiple_t(result)
    return result
