"""Kruskal-Wallis rank-based omnibus test for Column and Grouped tables.

The test statistic and tie correction follow base R ``kruskal.test()`` and
SciPy's ``kruskal()``. Grouped tables use the shared replicate-pooling rules in
:mod:`app.stats.grouping`. Values are divided by a power of two near the largest
absolute value before summaries are computed; ranks, ties, and the dimensionless
test statistic/effect size are unchanged while extreme finite inputs stay finite.
"""

from __future__ import annotations

import math
import warnings

import numpy as np
from scipy import stats

from app.stats.column_data import (
    ParsedColumn,
    parse_numeric_column,
    power_of_two_scale,
)
from app.stats.common import NormalityTest
from app.stats.grouping import parse_pooled_group, resolve_grouped_columns
from app.stats.kruskal_wallis_checks import build_checks
from app.stats.kruskal_wallis_models import (
    KruskalWallisColumn,
    KruskalWallisGroupOption,
    KruskalWallisGroupSummary,
    KruskalWallisInput,
    KruskalWallisInputError,
    KruskalWallisOmnibus,
    KruskalWallisParams,
    KruskalWallisResult,
)
from app.stats.kruskal_wallis_summary import summarize_kruskal_wallis

__all__ = [
    "KruskalWallisColumn",
    "KruskalWallisInput",
    "KruskalWallisInputError",
    "KruskalWallisParams",
    "KruskalWallisResult",
    "compute_kruskal_wallis",
]


def _finite_or_none(value: float | None) -> float | None:
    if value is None:
        return None
    return value if math.isfinite(value) else None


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


def _resolve_groups(data: KruskalWallisInput) -> list[KruskalWallisGroupOption]:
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
        raise KruskalWallisInputError("Kruskal-Wallis is supported for Column and Grouped tables.")
    return [
        KruskalWallisGroupOption(
            group_index=index,
            title=title,
            column_indices=list(column_indices),
        )
        for index, (title, column_indices) in enumerate(raw_groups)
    ]


def _parsed_groups(
    data: KruskalWallisInput, groups: list[KruskalWallisGroupOption]
) -> list[ParsedColumn]:
    parsed: list[ParsedColumn] = []
    for group in groups:
        if len(group.column_indices) == 1:
            parsed.append(parse_numeric_column(data.rows, group.column_indices[0]))
        else:
            parsed.append(parse_pooled_group(data.rows, group.column_indices))
    return parsed


def _group_summary(
    group: KruskalWallisGroupOption,
    parsed: ParsedColumn,
    scaled_values: np.ndarray,
    scale: float,
    rank_sum: float | None,
    mean_rank: float | None,
) -> KruskalWallisGroupSummary:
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
    return KruskalWallisGroupSummary(
        group_index=group.group_index,
        title=group.title,
        column_indices=group.column_indices,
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
        normality=_normality(scaled_values),
        notes=notes,
    )


def _tie_information(values: np.ndarray) -> tuple[bool, float | None]:
    total = int(values.size)
    if total > 0:
        _, counts = np.unique(values, return_counts=True)
        tie_term = sum(int(count) ** 3 - int(count) for count in counts)
        ties_present = bool(np.any(counts > 1))
    else:
        tie_term = 0
        ties_present = False
    correction = 1.0 - tie_term / float(total**3 - total) if total >= 2 else None
    return ties_present, _finite_or_none(correction)


def _unavailable_omnibus(
    *,
    df: int,
    total_n: int,
    num_groups: int,
    ties_present: bool,
    tie_correction: float | None,
    note: str,
) -> KruskalWallisOmnibus:
    return KruskalWallisOmnibus(
        available=False,
        statistic=None,
        df=df,
        p_value=None,
        total_n=total_n,
        num_groups=num_groups,
        ties_present=ties_present,
        tie_correction=tie_correction,
        epsilon_squared=None,
        note=note,
    )


def _omnibus(
    sizes: list[int],
    rank_sums: list[float | None],
    *,
    num_groups: int,
    total_n: int,
    ties_present: bool,
    tie_correction: float | None,
) -> KruskalWallisOmnibus:
    df = num_groups - 1

    def unavailable(note: str) -> KruskalWallisOmnibus:
        return _unavailable_omnibus(
            df=df,
            total_n=total_n,
            num_groups=num_groups,
            ties_present=ties_present,
            tie_correction=tie_correction,
            note=note,
        )

    if any(size == 0 for size in sizes):
        return unavailable("Every group requires at least one numeric value")
    if total_n < 2:
        return unavailable("At least two observations are required")
    if tie_correction is None or not math.isfinite(tie_correction) or tie_correction <= 0.0:
        return unavailable("All values are tied; Kruskal-Wallis statistic is undefined")
    rank_term = 0.0
    for size, rank_sum in zip(sizes, rank_sums, strict=True):
        assert rank_sum is not None
        rank_term += rank_sum * rank_sum / size
    raw_statistic = 12.0 * rank_term / (total_n * (total_n + 1)) - 3.0 * (total_n + 1)
    statistic = raw_statistic / tie_correction
    if not math.isfinite(statistic):
        return unavailable("Kruskal-Wallis statistic is not computable for these data")
    p_value = float(stats.chi2.sf(statistic, df))
    if not math.isfinite(p_value):
        return unavailable("Kruskal-Wallis statistic is not computable for these data")
    epsilon = min(1.0, max(0.0, statistic / (total_n - 1)))
    return KruskalWallisOmnibus(
        available=True,
        statistic=_finite_or_none(statistic),
        df=df,
        p_value=_finite_or_none(min(1.0, max(0.0, p_value))),
        total_n=total_n,
        num_groups=num_groups,
        ties_present=ties_present,
        tie_correction=_finite_or_none(tie_correction),
        epsilon_squared=_finite_or_none(epsilon),
        note=None,
    )


def compute_kruskal_wallis(
    data: KruskalWallisInput, params: KruskalWallisParams
) -> KruskalWallisResult:
    """Run the Kruskal-Wallis omnibus test for the resolved groups."""
    groups = _resolve_groups(data)
    if len(groups) < 2:
        raise KruskalWallisInputError(
            "At least two groups are required for the Kruskal-Wallis test."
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
    ties_present, tie_correction = _tie_information(concatenated)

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
    omnibus = _omnibus(
        sizes,
        rank_sums,
        num_groups=len(groups),
        total_n=total_n,
        ties_present=ties_present,
        tie_correction=tie_correction,
    )
    result = KruskalWallisResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        groups=groups,
        group_summaries=summaries,
        omnibus=omnibus,
        checks=[],
        summary="",
    )
    result.checks = build_checks(result)
    result.summary = summarize_kruskal_wallis(result)
    return result
