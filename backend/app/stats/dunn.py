"""Dunn post-hoc pairwise comparisons following a Kruskal-Wallis analysis.

Column tables treat every column as one group. Grouped tables reuse the
replicate-pooling rules in :mod:`app.stats.grouping`: columns sharing a
non-blank group header form one group, and each ungrouped column is its own
group. All pairwise comparisons use pooled average ranks with the standard
tie-corrected Dunn standard error, two-sided normal p-values, and an explicit
multiple-comparison adjustment (default Holm). Comparisons involving empty
groups, or every comparison when the pooled ranks have zero variance, are
reported with a note and excluded from the adjustment family.
"""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from app.stats.column_data import ParsedColumn, parse_numeric_column, power_of_two_scale
from app.stats.dunn_checks import build_checks
from app.stats.dunn_models import (
    DunnPosthocAdjustmentResult,
    DunnPosthocColumn,
    DunnPosthocComparison,
    DunnPosthocGroupOption,
    DunnPosthocGroupSummary,
    DunnPosthocInput,
    DunnPosthocInputError,
    DunnPosthocParams,
    DunnPosthocResult,
)
from app.stats.dunn_summary import summarize_dunn_posthoc
from app.stats.grouping import parse_pooled_group, resolve_grouped_columns
from app.stats.p_adjust import adjust_p_values

__all__ = [
    "DunnPosthocColumn",
    "DunnPosthocInput",
    "DunnPosthocInputError",
    "DunnPosthocParams",
    "DunnPosthocResult",
    "compute_dunn_posthoc",
]


def _finite_or_none(value: float | None) -> float | None:
    if value is None:
        return None
    return value if math.isfinite(value) else None


def _resolve_groups(data: DunnPosthocInput) -> list[DunnPosthocGroupOption]:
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
        raise DunnPosthocInputError(
            "Dunn post-hoc comparisons are supported for Column and Grouped tables."
        )
    return [
        DunnPosthocGroupOption(
            group_index=index,
            title=title,
            column_indices=list(column_indices),
        )
        for index, (title, column_indices) in enumerate(raw_groups)
    ]


def _parsed_groups(
    data: DunnPosthocInput, groups: list[DunnPosthocGroupOption]
) -> list[ParsedColumn]:
    parsed: list[ParsedColumn] = []
    for group in groups:
        if len(group.column_indices) == 1:
            parsed.append(parse_numeric_column(data.rows, group.column_indices[0]))
        else:
            parsed.append(parse_pooled_group(data.rows, group.column_indices))
    return parsed


def _group_summary(
    group: DunnPosthocGroupOption,
    parsed: ParsedColumn,
    scaled_values: np.ndarray,
    scale: float,
    rank_sum: float | None,
    mean_rank: float | None,
) -> DunnPosthocGroupSummary:
    n = int(scaled_values.size)
    mean: float | None = None
    sd: float | None = None
    median: float | None = None
    if n >= 1:
        mean = float(np.mean(scaled_values)) * scale
        median = float(np.median(scaled_values)) * scale
    if n >= 2:
        sd = float(np.std(scaled_values, ddof=1)) * scale
    notes: list[str] = []
    if parsed.non_numeric:
        notes.append(f"{parsed.non_numeric} non-numeric or non-finite cell(s) were ignored.")
    return DunnPosthocGroupSummary(
        group_index=group.group_index,
        title=group.title,
        column_indices=group.column_indices,
        n=n,
        missing=parsed.missing,
        non_numeric=parsed.non_numeric,
        mean=_finite_or_none(mean),
        sd=_finite_or_none(sd),
        median=_finite_or_none(median),
        rank_sum=_finite_or_none(rank_sum),
        mean_rank=_finite_or_none(mean_rank),
        notes=notes,
    )


def _tie_information(values: np.ndarray) -> tuple[bool, float | None, float]:
    total = int(values.size)
    if total > 0:
        _, counts = np.unique(values, return_counts=True)
        tie_term = float(sum(int(count) ** 3 - int(count) for count in counts))
        ties_present = bool(np.any(counts > 1))
    else:
        tie_term = 0.0
        ties_present = False
    correction = 1.0 - tie_term / float(total**3 - total) if total >= 2 else None
    return ties_present, _finite_or_none(correction), tie_term


def _unavailable_comparison(
    comparison_index: int,
    group_a: DunnPosthocGroupOption,
    group_b: DunnPosthocGroupOption,
    note: str,
) -> DunnPosthocComparison:
    return DunnPosthocComparison(
        comparison_index=comparison_index,
        group_a_index=group_a.group_index,
        group_b_index=group_b.group_index,
        group_a_title=group_a.title,
        group_b_title=group_b.title,
        available=False,
        note=note,
    )


def _run_comparison(
    comparison_index: int,
    pair: tuple[int, int],
    groups: list[DunnPosthocGroupOption],
    sizes: list[int],
    mean_ranks: list[float | None],
    *,
    rank_variance: float,
    confidence_level: float,
) -> DunnPosthocComparison:
    index_a, index_b = pair
    group_a = groups[index_a]
    group_b = groups[index_b]

    def unavailable(note: str) -> DunnPosthocComparison:
        return _unavailable_comparison(comparison_index, group_a, group_b, note)

    if sizes[index_a] == 0 or sizes[index_b] == 0:
        return unavailable("Every group requires at least one numeric value")
    if rank_variance <= 0.0:
        return unavailable("All values are tied; Dunn comparisons are undefined")

    mean_rank_a = mean_ranks[index_a]
    mean_rank_b = mean_ranks[index_b]
    assert mean_rank_a is not None and mean_rank_b is not None
    mean_rank_difference = mean_rank_a - mean_rank_b
    standard_error = math.sqrt(rank_variance * (1.0 / sizes[index_a] + 1.0 / sizes[index_b]))
    z_value = mean_rank_difference / standard_error
    if not math.isfinite(z_value):
        return unavailable("Dunn comparison statistic is not computable")
    p_value = min(1.0, max(0.0, float(2.0 * stats.norm.sf(abs(z_value)))))
    z_critical = float(stats.norm.isf((1.0 - confidence_level) / 2.0))
    half_width = z_critical * standard_error
    return DunnPosthocComparison(
        comparison_index=comparison_index,
        group_a_index=group_a.group_index,
        group_b_index=group_b.group_index,
        group_a_title=group_a.title,
        group_b_title=group_b.title,
        available=True,
        z_value=z_value,
        p_value=p_value,
        mean_rank_difference=mean_rank_difference,
        ci_lower=float(mean_rank_difference - half_width),
        ci_upper=float(mean_rank_difference + half_width),
    )


def _apply_adjustment(
    comparisons: list[DunnPosthocComparison], params: DunnPosthocParams
) -> DunnPosthocAdjustmentResult:
    available: list[tuple[DunnPosthocComparison, float]] = []
    for comparison in comparisons:
        if comparison.available and comparison.p_value is not None:
            available.append((comparison, comparison.p_value))
    adjusted = adjust_p_values([p_value for _, p_value in available], params.adjustment)
    for comparison, p_value in available:
        comparison.raw_rejected = p_value <= params.alpha
    for (comparison, _), adjusted_p in zip(available, adjusted, strict=True):
        comparison.adjusted_p_value = adjusted_p
        comparison.rejected = adjusted_p <= params.alpha
    return DunnPosthocAdjustmentResult(
        method=params.adjustment,
        total_comparisons=len(comparisons),
        family_size=len(available),
        raw_rejections=sum(1 for comparison, _ in available if comparison.raw_rejected),
        adjusted_rejections=sum(1 for comparison, _ in available if comparison.rejected),
    )


def compute_dunn_posthoc(data: DunnPosthocInput, params: DunnPosthocParams) -> DunnPosthocResult:
    """Run all-pairs Dunn post-hoc comparisons for the resolved groups."""
    groups = _resolve_groups(data)
    if len(groups) < 2:
        raise DunnPosthocInputError(
            "At least two groups are required for Dunn post-hoc comparisons."
        )
    parsed = _parsed_groups(data, groups)
    all_values = [value for group in parsed for value in group.values]
    max_absolute = max([abs(value) for value in all_values] + [0.0])
    scale = power_of_two_scale(max_absolute)
    scaled_values = [np.asarray(group.values, dtype=float) / scale for group in parsed]
    concatenated = np.concatenate(scaled_values)
    total_n = int(concatenated.size)
    ranks = (
        stats.rankdata(concatenated, method="average")
        if total_n > 0
        else np.asarray([], dtype=float)
    )
    ties_present, tie_correction, tie_term = _tie_information(concatenated)
    rank_variance = (
        total_n * (total_n + 1) / 12.0 - tie_term / (12.0 * (total_n - 1)) if total_n >= 2 else 0.0
    )

    sizes = [int(values.size) for values in scaled_values]
    rank_sums: list[float | None] = []
    mean_ranks: list[float | None] = []
    cursor = 0
    for size in sizes:
        if size > 0:
            group_ranks = ranks[cursor : cursor + size]
            rank_sums.append(float(np.sum(group_ranks)))
            mean_ranks.append(float(np.mean(group_ranks)))
            cursor += size
        else:
            rank_sums.append(None)
            mean_ranks.append(None)

    summaries = [
        _group_summary(
            group,
            parsed_group,
            scaled,
            scale,
            rank_sum,
            mean_rank,
        )
        for group, parsed_group, scaled, rank_sum, mean_rank in zip(
            groups,
            parsed,
            scaled_values,
            rank_sums,
            mean_ranks,
            strict=True,
        )
    ]
    pairs = [
        (index_a, index_b)
        for index_a in range(len(groups) - 1)
        for index_b in range(index_a + 1, len(groups))
    ]
    comparisons = [
        _run_comparison(
            comparison_index,
            pair,
            groups,
            sizes,
            mean_ranks,
            rank_variance=rank_variance,
            confidence_level=params.confidence_level,
        )
        for comparison_index, pair in enumerate(pairs)
    ]
    adjustment = _apply_adjustment(comparisons, params)
    result = DunnPosthocResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        groups=groups,
        group_summaries=summaries,
        comparisons=comparisons,
        adjustment=adjustment,
        total_n=total_n,
        num_groups=len(groups),
        ties_present=ties_present,
        tie_correction=tie_correction,
        checks=[],
        summary="",
    )
    result.checks = build_checks(result)
    result.summary = summarize_dunn_posthoc(result)
    return result
