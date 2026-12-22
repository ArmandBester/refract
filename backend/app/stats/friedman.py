"""Friedman's repeated-measures rank test for Grouped tables.

Rows are blocks (subjects) and each resolved group is one treatment column.
The tie-corrected statistic and chi-square p-value follow base R
``friedman.test()``. Rows with a missing or non-numeric cell in any group are
excluded listwise and counted. Values are divided by a power of two before
summaries are computed; ranks, ties, and the dimensionless statistic and effect
size are unchanged while extreme finite inputs stay finite.
"""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from app.stats.column_data import (
    ParsedColumn,
    parse_numeric_column,
    power_of_two_scale,
)
from app.stats.common import shapiro_wilk
from app.stats.friedman_checks import build_checks
from app.stats.friedman_models import (
    FriedmanBlocks,
    FriedmanBlockSummary,
    FriedmanColumn,
    FriedmanGroupOption,
    FriedmanGroupSummary,
    FriedmanInput,
    FriedmanInputError,
    FriedmanOmnibus,
    FriedmanParams,
    FriedmanResult,
)
from app.stats.friedman_summary import summarize_friedman
from app.stats.grouping import resolve_grouped_columns

__all__ = [
    "FriedmanBlocks",
    "FriedmanColumn",
    "FriedmanInput",
    "FriedmanInputError",
    "FriedmanParams",
    "FriedmanResult",
    "compute_friedman",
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


def _resolve_groups(data: FriedmanInput) -> list[FriedmanGroupOption]:
    if data.kind != "grouped":
        raise FriedmanInputError("Friedman's test is supported for Grouped tables only.")
    resolved = resolve_grouped_columns(data.columns)
    groups: list[FriedmanGroupOption] = []
    for index, group in enumerate(resolved):
        if len(group.column_indices) != 1:
            raise FriedmanInputError(
                "Friedman's test requires each group to be one column; "
                f"group '{group.title}' contains {len(group.column_indices)} columns. "
                "Use one column per treatment for repeated-measures data."
            )
        groups.append(
            FriedmanGroupOption(
                group_index=index,
                title=group.title,
                column_index=group.column_indices[0],
            )
        )
    if len(groups) < 2:
        raise FriedmanInputError("At least two groups are required for the Friedman test.")
    return groups


def _group_summary(
    group: FriedmanGroupOption,
    parsed: ParsedColumn,
    scaled_values: np.ndarray,
    scale: float,
    rank_sum: float | None,
    mean_rank: float | None,
) -> FriedmanGroupSummary:
    n = int(scaled_values.size)
    mean: float | None = None
    sd: float | None = None
    median: float | None = None
    q1: float | None = None
    q3: float | None = None
    iqr: float | None = None
    if n >= 1:
        mean = float(np.mean(scaled_values)) * scale
        q1_scaled, median_scaled, q3_scaled = (
            float(value) for value in np.quantile(scaled_values, [0.25, 0.5, 0.75], method="linear")
        )
        q1 = q1_scaled * scale
        median = median_scaled * scale
        q3 = q3_scaled * scale
        iqr = (q3_scaled - q1_scaled) * scale
    if n >= 2:
        sd = float(np.std(scaled_values, ddof=1)) * scale
    notes: list[str] = []
    if parsed.non_numeric:
        notes.append(f"{parsed.non_numeric} non-numeric or non-finite cell(s) were ignored.")
    return FriedmanGroupSummary(
        group_index=group.group_index,
        title=group.title,
        column_index=group.column_index,
        n=n,
        missing=parsed.missing,
        non_numeric=parsed.non_numeric,
        mean=_finite_or_none(mean),
        sd=_finite_or_none(sd),
        median=_finite_or_none(median),
        q1=_finite_or_none(q1),
        q3=_finite_or_none(q3),
        iqr=_finite_or_none(iqr),
        rank_sum=_finite_or_none(rank_sum),
        mean_rank=_finite_or_none(mean_rank),
        normality=shapiro_wilk(scaled_values),
        notes=notes,
    )


def _omnibus(
    rank_sums: list[float],
    *,
    blocks_used: int,
    num_groups: int,
    ties_present: bool,
    tie_correction: float | None,
) -> FriedmanOmnibus:
    df = num_groups - 1

    def unavailable(note: str) -> FriedmanOmnibus:
        return FriedmanOmnibus(
            available=False,
            statistic=None,
            df=df,
            p_value=None,
            total_blocks=blocks_used,
            num_groups=num_groups,
            ties_present=ties_present,
            tie_correction=_finite_or_none(tie_correction),
            kendall_w=None,
            note=note,
        )

    if blocks_used < 2:
        return unavailable("At least two complete blocks are required")
    if tie_correction is None or not math.isfinite(tie_correction) or tie_correction <= 0.0:
        return unavailable(
            "All rankings within every block are tied; Friedman statistic is undefined"
        )
    rank_term = sum(value * value for value in rank_sums)
    raw_statistic = 12.0 * rank_term / (
        blocks_used * num_groups * (num_groups + 1)
    ) - 3.0 * blocks_used * (num_groups + 1)
    statistic = raw_statistic / tie_correction
    if not math.isfinite(statistic):
        return unavailable("Friedman statistic is not computable for these data")
    p_value = float(stats.chi2.sf(statistic, df))
    if not math.isfinite(p_value):
        return unavailable("Friedman statistic is not computable for these data")
    kendall_w = min(1.0, max(0.0, statistic / (blocks_used * (num_groups - 1))))
    return FriedmanOmnibus(
        available=True,
        statistic=_finite_or_none(statistic),
        df=df,
        p_value=_finite_or_none(min(1.0, max(0.0, p_value))),
        total_blocks=blocks_used,
        num_groups=num_groups,
        ties_present=ties_present,
        tie_correction=_finite_or_none(tie_correction),
        kendall_w=_finite_or_none(kendall_w),
        note=None,
    )


def compute_friedman(data: FriedmanInput, params: FriedmanParams) -> FriedmanResult:
    """Run Friedman's test on aligned Grouped-table rows."""
    groups = _resolve_groups(data)
    num_groups = len(groups)
    parsed = [parse_numeric_column(data.rows, group.column_index) for group in groups]
    values_by_row = [
        dict(zip(parsed_group.row_indices, parsed_group.values, strict=True))
        for parsed_group in parsed
    ]

    used_rows: list[int] = []
    raw_blocks: list[list[float]] = []
    excluded_rows = 0
    excluded_missing_cells = 0
    excluded_non_numeric_cells = 0
    for row_index in range(len(data.rows)):
        row_values = [values.get(row_index) for values in values_by_row]
        if all(value is not None for value in row_values):
            used_rows.append(row_index)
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
    block_summaries: list[FriedmanBlockSummary] = []
    tie_term = 0.0
    ties_present = False
    for row_index, block in zip(used_rows, scaled_blocks, strict=True):
        block_ranks = np.asarray(stats.rankdata(block, method="average"), dtype=float)
        _, counts = np.unique(block, return_counts=True)
        tied = bool(np.any(counts > 1))
        ties_present = ties_present or tied
        if tied:
            tie_term += sum(int(count) ** 3 - int(count) for count in counts)
        for group_index, rank in enumerate(block_ranks):
            rank_sums[group_index] += float(rank)
        block_summaries.append(
            FriedmanBlockSummary(
                row_index=row_index,
                ranks=[float(rank) for rank in block_ranks],
                tied=tied,
            )
        )

    denominator = blocks_used * (num_groups**3 - num_groups) if blocks_used >= 1 else 0
    tie_correction = 1.0 - tie_term / float(denominator) if denominator > 0 else None

    group_summaries: list[FriedmanGroupSummary] = []
    for group_index, (group, parsed_group) in enumerate(zip(groups, parsed, strict=True)):
        column_scaled = np.asarray([block[group_index] for block in scaled_blocks], dtype=float)
        rank_sum = rank_sums[group_index] if blocks_used >= 1 else None
        mean_rank = rank_sums[group_index] / blocks_used if blocks_used >= 1 else None
        group_summaries.append(
            _group_summary(group, parsed_group, column_scaled, scale, rank_sum, mean_rank)
        )

    omnibus = _omnibus(
        rank_sums,
        blocks_used=blocks_used,
        num_groups=num_groups,
        ties_present=ties_present,
        tie_correction=tie_correction,
    )
    result = FriedmanResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        groups=groups,
        blocks=FriedmanBlocks(
            total_rows=len(data.rows),
            blocks_used=blocks_used,
            excluded_rows=excluded_rows,
            excluded_missing_cells=excluded_missing_cells,
            excluded_non_numeric_cells=excluded_non_numeric_cells,
        ),
        block_summaries=block_summaries,
        group_summaries=group_summaries,
        omnibus=omnibus,
        checks=[],
        summary="",
    )
    result.checks = build_checks(result)
    result.summary = summarize_friedman(result)
    return result
