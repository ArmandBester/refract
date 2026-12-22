"""Nemenyi all-pairs post-hoc comparisons following Friedman's test.

Grouped tables only. Each resolved group must be one treatment column and
each table row is one block. Comparisons use within-block ranks and the
studentized range distribution with ``k`` groups and infinite degrees of
freedom, matching the standard Nemenyi (Demšar 2006) procedure.
"""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from app.stats.column_data import ParsedColumn, parse_numeric_column, power_of_two_scale
from app.stats.grouping import resolve_grouped_columns
from app.stats.nemenyi_checks import build_checks
from app.stats.nemenyi_models import (
    NemenyiBlocks,
    NemenyiColumn,
    NemenyiComparison,
    NemenyiGroupOption,
    NemenyiGroupSummary,
    NemenyiInput,
    NemenyiInputError,
    NemenyiParams,
    NemenyiResult,
)
from app.stats.nemenyi_summary import summarize_nemenyi

__all__ = [
    "NemenyiColumn",
    "NemenyiInput",
    "NemenyiInputError",
    "NemenyiParams",
    "NemenyiResult",
    "compute_nemenyi",
]


def _finite_or_none(value: float | None) -> float | None:
    if value is None:
        return None
    return value if math.isfinite(value) else None


def _cell_status(raw: str | None) -> str:
    if raw is None or raw.strip() == "":
        return "missing"
    try:
        value = float(raw.strip())
    except ValueError:
        return "non_numeric"
    return "numeric" if math.isfinite(value) else "non_numeric"


def _resolve_groups(data: NemenyiInput) -> list[NemenyiGroupOption]:
    if data.kind != "grouped":
        raise NemenyiInputError("Nemenyi comparisons are supported for Grouped tables only.")
    resolved = resolve_grouped_columns(data.columns)
    groups: list[NemenyiGroupOption] = []
    for index, group in enumerate(resolved):
        if len(group.column_indices) != 1:
            raise NemenyiInputError(
                "Nemenyi comparisons require each group to be one column; "
                f"group '{group.title}' contains {len(group.column_indices)} columns."
            )
        groups.append(
            NemenyiGroupOption(
                group_index=index,
                title=group.title,
                column_index=group.column_indices[0],
            )
        )
    if len(groups) < 2:
        raise NemenyiInputError("At least two groups are required for Nemenyi comparisons.")
    return groups


def _group_summary(
    group: NemenyiGroupOption,
    parsed: ParsedColumn,
    scaled_values: np.ndarray,
    scale: float,
    rank_sum: float | None,
    mean_rank: float | None,
) -> NemenyiGroupSummary:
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
    return NemenyiGroupSummary(
        group_index=group.group_index,
        title=group.title,
        column_index=group.column_index,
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


def _unavailable_comparison(
    comparison_index: int,
    group_a: NemenyiGroupOption,
    group_b: NemenyiGroupOption,
    note: str,
) -> NemenyiComparison:
    return NemenyiComparison(
        comparison_index=comparison_index,
        group_a_index=group_a.group_index,
        group_b_index=group_b.group_index,
        group_a_title=group_a.title,
        group_b_title=group_b.title,
        available=False,
        note=note,
    )


def compute_nemenyi(data: NemenyiInput, params: NemenyiParams) -> NemenyiResult:
    """Run Nemenyi all-pairs comparisons for the resolved groups."""
    groups = _resolve_groups(data)
    num_groups = len(groups)
    parsed = [parse_numeric_column(data.rows, group.column_index) for group in groups]
    values_by_row = [
        dict(zip(parsed_group.row_indices, parsed_group.values, strict=True))
        for parsed_group in parsed
    ]

    raw_blocks: list[list[float]] = []
    excluded_rows = 0
    excluded_missing_cells = 0
    excluded_non_numeric_cells = 0
    for row_index in range(len(data.rows)):
        row_values = [values.get(row_index) for values in values_by_row]
        if all(value is not None for value in row_values):
            raw_blocks.append([float(value) for value in row_values if value is not None])
            continue
        excluded_rows += 1
        row = data.rows[row_index]
        for group in groups:
            raw = row[group.column_index] if group.column_index < len(row) else None
            status = _cell_status(raw)
            if status == "missing":
                excluded_missing_cells += 1
            elif status == "non_numeric":
                excluded_non_numeric_cells += 1

    all_values = [value for block in raw_blocks for value in block]
    max_absolute = max([abs(value) for value in all_values] + [0.0])
    scale = power_of_two_scale(max_absolute)
    blocks_used = len(raw_blocks)
    scaled_blocks = [[value / scale for value in block] for block in raw_blocks]

    rank_sums = [0.0] * num_groups
    ties_present = False
    for block in scaled_blocks:
        ranks = np.asarray(stats.rankdata(block, method="average"), dtype=float)
        for group_index, rank in enumerate(ranks):
            rank_sums[group_index] += float(rank)
        _, counts = np.unique(block, return_counts=True)
        if np.any(counts > 1):
            ties_present = True

    mean_ranks = [
        rank_sums[group_index] / blocks_used if blocks_used >= 1 else None
        for group_index in range(num_groups)
    ]

    group_summaries: list[NemenyiGroupSummary] = []
    for group_index, (group, parsed_group) in enumerate(zip(groups, parsed, strict=True)):
        column_scaled = np.asarray([block[group_index] for block in scaled_blocks], dtype=float)
        rank_sum = rank_sums[group_index] if blocks_used >= 1 else None
        mean_rank = mean_ranks[group_index]
        group_summaries.append(
            _group_summary(group, parsed_group, column_scaled, scale, rank_sum, mean_rank)
        )

    pairs = [
        (index_a, index_b)
        for index_a in range(num_groups - 1)
        for index_b in range(index_a + 1, num_groups)
    ]
    comparisons: list[NemenyiComparison] = []
    for comparison_index, (index_a, index_b) in enumerate(pairs):
        group_a = groups[index_a]
        group_b = groups[index_b]
        if blocks_used < 2:
            comparisons.append(
                _unavailable_comparison(
                    comparison_index, group_a, group_b, "At least two complete blocks are required"
                )
            )
            continue
        rank_sum_a = rank_sums[index_a]
        rank_sum_b = rank_sums[index_b]
        mean_rank_a = mean_ranks[index_a]
        mean_rank_b = mean_ranks[index_b]
        assert mean_rank_a is not None and mean_rank_b is not None
        q_statistic = abs(rank_sum_a - rank_sum_b) / math.sqrt(
            blocks_used * num_groups * (num_groups + 1) / 12.0
        )
        if not math.isfinite(q_statistic):
            comparisons.append(
                _unavailable_comparison(
                    comparison_index, group_a, group_b, "Nemenyi statistic is not computable"
                )
            )
            continue
        p_value = min(
            1.0, max(0.0, float(stats.studentized_range.sf(q_statistic, num_groups, float("inf"))))
        )
        if not math.isfinite(p_value):
            comparisons.append(
                _unavailable_comparison(
                    comparison_index, group_a, group_b, "Nemenyi statistic is not computable"
                )
            )
            continue
        mean_rank_difference = mean_rank_a - mean_rank_b
        q_critical = float(
            stats.studentized_range.isf(1.0 - params.confidence_level, num_groups, float("inf"))
        )
        mean_rank_se = math.sqrt(num_groups * (num_groups + 1) / (12.0 * blocks_used))
        half_width = q_critical * mean_rank_se
        comparisons.append(
            NemenyiComparison(
                comparison_index=comparison_index,
                group_a_index=group_a.group_index,
                group_b_index=group_b.group_index,
                group_a_title=group_a.title,
                group_b_title=group_b.title,
                available=True,
                q_statistic=_finite_or_none(q_statistic),
                p_value=_finite_or_none(p_value),
                mean_rank_difference=_finite_or_none(mean_rank_difference),
                ci_lower=_finite_or_none(mean_rank_difference - half_width),
                ci_upper=_finite_or_none(mean_rank_difference + half_width),
                rejected=p_value <= params.alpha,
            )
        )

    result = NemenyiResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        groups=groups,
        blocks=NemenyiBlocks(
            total_rows=len(data.rows),
            blocks_used=blocks_used,
            excluded_rows=excluded_rows,
            excluded_missing_cells=excluded_missing_cells,
            excluded_non_numeric_cells=excluded_non_numeric_cells,
        ),
        group_summaries=group_summaries,
        comparisons=comparisons,
        num_groups=num_groups,
        total_n=blocks_used * num_groups,
        ties_present=ties_present,
        checks=[],
        summary="",
    )
    result.checks = build_checks(result)
    result.summary = summarize_nemenyi(result)
    return result
