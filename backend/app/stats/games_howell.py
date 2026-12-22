"""Games-Howell post-hoc comparisons for unequal sample sizes and variances.

Column tables treat every column as one group. Grouped tables reuse the
replicate-pooling rules in :mod:`app.stats.grouping`. Each pairwise comparison
uses only the two groups' variances and sample sizes: an unpooled Welch standard
error, a pair-specific Welch-Satterthwaite degrees of freedom, and the
studentized range distribution with the total number of groups for the
family-wise p-value and simultaneous confidence interval. Values are divided by
a power of two before computation so extreme finite data stays finite;
scale-dependent outputs are multiplied back afterwards.
"""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from app.stats.column_data import ParsedColumn, parse_numeric_column, power_of_two_scale
from app.stats.common import bartlett_homogeneity, shapiro_wilk
from app.stats.games_howell_checks import build_checks
from app.stats.games_howell_models import (
    GamesHowellColumn,
    GamesHowellComparison,
    GamesHowellGroupOption,
    GamesHowellGroupSummary,
    GamesHowellInput,
    GamesHowellInputError,
    GamesHowellParams,
    GamesHowellResult,
)
from app.stats.games_howell_summary import summarize_games_howell
from app.stats.grouping import parse_pooled_group, resolve_grouped_columns

__all__ = [
    "GamesHowellColumn",
    "GamesHowellInput",
    "GamesHowellInputError",
    "GamesHowellParams",
    "GamesHowellResult",
    "compute_games_howell",
]

_MISSING_SIZE_NOTE = "Every group requires at least 2 numeric values"
_ZERO_PAIR_VARIANCE_NOTE = "Both groups have zero variance; Games-Howell comparison is undefined"
_NOT_COMPUTABLE_NOTE = "Games-Howell comparison is not computable for these data"


def _finite_or_none(value: float | None) -> float | None:
    if value is None:
        return None
    return value if math.isfinite(value) else None


def _resolve_groups(data: GamesHowellInput) -> list[GamesHowellGroupOption]:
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
        raise GamesHowellInputError("Games-Howell is supported for Column and Grouped tables.")
    return [
        GamesHowellGroupOption(
            group_index=index,
            title=title,
            column_indices=list(column_indices),
        )
        for index, (title, column_indices) in enumerate(raw_groups)
    ]


def _parsed_groups(
    data: GamesHowellInput, groups: list[GamesHowellGroupOption]
) -> list[ParsedColumn]:
    parsed: list[ParsedColumn] = []
    for group in groups:
        if len(group.column_indices) == 1:
            parsed.append(parse_numeric_column(data.rows, group.column_indices[0]))
        else:
            parsed.append(parse_pooled_group(data.rows, group.column_indices))
    return parsed


def _group_summary(
    group: GamesHowellGroupOption,
    parsed: ParsedColumn,
    scaled_values: np.ndarray,
    scale: float,
) -> GamesHowellGroupSummary:
    n = int(scaled_values.size)
    mean = float(np.mean(scaled_values)) * scale if n >= 1 else None
    sd = float(np.std(scaled_values, ddof=1)) * scale if n >= 2 else None
    variance = float(np.var(scaled_values, ddof=1)) * scale * scale if n >= 2 else None
    median = float(np.median(scaled_values)) * scale if n >= 1 else None
    notes: list[str] = []
    if parsed.non_numeric:
        notes.append(f"{parsed.non_numeric} non-numeric or non-finite cell(s) were ignored.")
    return GamesHowellGroupSummary(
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
    group_a: GamesHowellGroupOption,
    group_b: GamesHowellGroupOption,
    note: str,
) -> GamesHowellComparison:
    return GamesHowellComparison(
        comparison_index=comparison_index,
        group_a_index=group_a.group_index,
        group_b_index=group_b.group_index,
        group_a_title=group_a.title,
        group_b_title=group_b.title,
        available=False,
        note=note,
    )


def _pairwise_comparison(
    params: GamesHowellParams,
    comparison_index: int,
    index_a: int,
    index_b: int,
    groups: list[GamesHowellGroupOption],
    means: list[float],
    variances: list[float],
    sizes: list[int],
    scale: float,
    missing_size_note: str | None,
) -> GamesHowellComparison:
    group_a = groups[index_a]
    group_b = groups[index_b]
    if missing_size_note is not None:
        return _unavailable_comparison(comparison_index, group_a, group_b, missing_size_note)

    k = len(groups)
    component_a = variances[index_a] / sizes[index_a]
    component_b = variances[index_b] / sizes[index_b]
    se_squared = component_a + component_b
    if not math.isfinite(se_squared) or se_squared <= 0.0:
        return _unavailable_comparison(comparison_index, group_a, group_b, _ZERO_PAIR_VARIANCE_NOTE)

    denominator = component_a * component_a / (sizes[index_a] - 1) + component_b * component_b / (
        sizes[index_b] - 1
    )
    mean_difference = means[index_a] - means[index_b]
    standard_error = math.sqrt(se_squared)
    df = se_squared * se_squared / denominator
    q_statistic = math.sqrt(2.0) * abs(mean_difference) / standard_error
    q_critical = float(stats.studentized_range.isf(1.0 - params.confidence_level, k, df))
    if (
        not math.isfinite(df)
        or df <= 0.0
        or not math.isfinite(q_statistic)
        or not math.isfinite(q_critical)
        or q_critical <= 0.0
    ):
        return _unavailable_comparison(comparison_index, group_a, group_b, _NOT_COMPUTABLE_NOTE)

    p_value = min(1.0, max(0.0, float(stats.studentized_range.sf(q_statistic, k, df))))
    half_width = q_critical * standard_error / math.sqrt(2.0)
    return GamesHowellComparison(
        comparison_index=comparison_index,
        group_a_index=group_a.group_index,
        group_b_index=group_b.group_index,
        group_a_title=group_a.title,
        group_b_title=group_b.title,
        available=True,
        mean_difference=_finite_or_none(mean_difference * scale),
        standard_error=_finite_or_none(standard_error * scale),
        df=_finite_or_none(df),
        q_statistic=_finite_or_none(q_statistic),
        q_critical=_finite_or_none(q_critical),
        p_value=_finite_or_none(p_value),
        rejected=p_value <= params.alpha,
        ci_lower=_finite_or_none((mean_difference - half_width) * scale),
        ci_upper=_finite_or_none((mean_difference + half_width) * scale),
    )


def compute_games_howell(data: GamesHowellInput, params: GamesHowellParams) -> GamesHowellResult:
    """Run Games-Howell all-pairs comparisons for the resolved groups."""
    groups = _resolve_groups(data)
    if len(groups) < 2:
        raise GamesHowellInputError(
            "At least two groups are required for Games-Howell comparisons."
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
    missing_size_note = _MISSING_SIZE_NOTE if any(size < 2 for size in sizes) else None
    means: list[float] = []
    variances: list[float] = []
    if missing_size_note is None:
        means = [float(np.mean(values)) for values in scaled_values]
        variances = [float(np.var(values, ddof=1)) for values in scaled_values]
    pairs = [(index_a, index_b) for index_a in range(k - 1) for index_b in range(index_a + 1, k)]
    comparisons = [
        _pairwise_comparison(
            params,
            comparison_index,
            index_a,
            index_b,
            groups,
            means,
            variances,
            sizes,
            scale,
            missing_size_note,
        )
        for comparison_index, (index_a, index_b) in enumerate(pairs)
    ]
    result = GamesHowellResult(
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
    result.summary = summarize_games_howell(result)
    return result
