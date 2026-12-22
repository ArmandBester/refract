"""Tamhane T2 post-hoc comparisons for unequal sample sizes and variances.

Column tables treat every column as one group. Grouped tables reuse the
replicate-pooling rules in :mod:`app.stats.grouping`. Each pairwise comparison
uses only the two groups' variances and sample sizes: an unpooled Welch standard
error, a pair-specific Welch-Satterthwaite degrees of freedom, and a two-sided
Welch t test. P-values are adjusted with the Dunn-Sidak inequality over all
``k (k - 1) / 2`` pairs, and pairwise confidence intervals use the matching
Sidak critical t value for the chosen confidence level. Values are divided by a
power of two before computation so extreme finite data stays finite;
scale-dependent outputs are multiplied back afterwards.
"""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from app.stats.column_data import ParsedColumn, parse_numeric_column, power_of_two_scale
from app.stats.common import bartlett_homogeneity, shapiro_wilk
from app.stats.grouping import parse_pooled_group, resolve_grouped_columns
from app.stats.tamhane_t2_checks import build_checks
from app.stats.tamhane_t2_models import (
    TamhaneT2Column,
    TamhaneT2Comparison,
    TamhaneT2GroupOption,
    TamhaneT2GroupSummary,
    TamhaneT2Input,
    TamhaneT2InputError,
    TamhaneT2Params,
    TamhaneT2Result,
)
from app.stats.tamhane_t2_summary import summarize_tamhane_t2

__all__ = [
    "TamhaneT2Column",
    "TamhaneT2Input",
    "TamhaneT2InputError",
    "TamhaneT2Params",
    "TamhaneT2Result",
    "compute_tamhane_t2",
]

_MISSING_SIZE_NOTE = "Every group requires at least 2 numeric values"
_ZERO_PAIR_VARIANCE_NOTE = "Both groups have zero variance; Tamhane T2 comparison is undefined"
_NOT_COMPUTABLE_NOTE = "Tamhane T2 comparison is not computable for these data"


def _finite_or_none(value: float | None) -> float | None:
    if value is None:
        return None
    return value if math.isfinite(value) else None


def _sidak_adjust(p_value: float, family_size: int) -> float:
    """Return min(1, 1 - (1 - p_value)^family_size) without cancellation."""
    if p_value >= 1.0:
        return 1.0
    if p_value <= 0.0:
        return 0.0
    adjusted = -math.expm1(family_size * math.log1p(-p_value))
    return min(1.0, max(0.0, adjusted))


def _resolve_groups(data: TamhaneT2Input) -> list[TamhaneT2GroupOption]:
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
        raise TamhaneT2InputError("Tamhane T2 is supported for Column and Grouped tables.")
    return [
        TamhaneT2GroupOption(
            group_index=index,
            title=title,
            column_indices=list(column_indices),
        )
        for index, (title, column_indices) in enumerate(raw_groups)
    ]


def _parsed_groups(data: TamhaneT2Input, groups: list[TamhaneT2GroupOption]) -> list[ParsedColumn]:
    parsed: list[ParsedColumn] = []
    for group in groups:
        if len(group.column_indices) == 1:
            parsed.append(parse_numeric_column(data.rows, group.column_indices[0]))
        else:
            parsed.append(parse_pooled_group(data.rows, group.column_indices))
    return parsed


def _group_summary(
    group: TamhaneT2GroupOption,
    parsed: ParsedColumn,
    scaled_values: np.ndarray,
    scale: float,
) -> TamhaneT2GroupSummary:
    n = int(scaled_values.size)
    mean = float(np.mean(scaled_values)) * scale if n >= 1 else None
    sd = float(np.std(scaled_values, ddof=1)) * scale if n >= 2 else None
    variance = float(np.var(scaled_values, ddof=1)) * scale * scale if n >= 2 else None
    median = float(np.median(scaled_values)) * scale if n >= 1 else None
    notes: list[str] = []
    if parsed.non_numeric:
        notes.append(f"{parsed.non_numeric} non-numeric or non-finite cell(s) were ignored.")
    return TamhaneT2GroupSummary(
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
    group_a: TamhaneT2GroupOption,
    group_b: TamhaneT2GroupOption,
    note: str,
) -> TamhaneT2Comparison:
    return TamhaneT2Comparison(
        comparison_index=comparison_index,
        group_a_index=group_a.group_index,
        group_b_index=group_b.group_index,
        group_a_title=group_a.title,
        group_b_title=group_b.title,
        available=False,
        note=note,
    )


def _critical_t(confidence_level: float, family_size: int, df: float) -> float | None:
    if not math.isfinite(df) or df <= 0.0:
        return None
    # Family-wise coverage C uses per-comparison coverage C^(1 / m).
    alpha_prime = -math.expm1(math.log(confidence_level) / family_size)
    value = float(stats.t.isf(alpha_prime / 2.0, df))
    return value if math.isfinite(value) and value > 0.0 else None


def _pairwise_comparison(
    params: TamhaneT2Params,
    comparison_index: int,
    index_a: int,
    index_b: int,
    groups: list[TamhaneT2GroupOption],
    means: list[float],
    variances: list[float],
    sizes: list[int],
    scale: float,
    family_size: int,
    missing_size_note: str | None,
) -> TamhaneT2Comparison:
    group_a = groups[index_a]
    group_b = groups[index_b]
    if missing_size_note is not None:
        return _unavailable_comparison(comparison_index, group_a, group_b, missing_size_note)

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
    t_statistic = mean_difference / standard_error
    t_critical = _critical_t(params.confidence_level, family_size, df)
    if t_critical is None or not math.isfinite(t_statistic):
        return _unavailable_comparison(comparison_index, group_a, group_b, _NOT_COMPUTABLE_NOTE)

    raw_p = min(1.0, max(0.0, float(2.0 * stats.t.sf(abs(t_statistic), df))))
    p_value = _sidak_adjust(raw_p, family_size)
    half_width = t_critical * standard_error
    return TamhaneT2Comparison(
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
        p_value=_finite_or_none(p_value),
        rejected=p_value <= params.alpha,
        ci_lower=_finite_or_none((mean_difference - half_width) * scale),
        ci_upper=_finite_or_none((mean_difference + half_width) * scale),
    )


def compute_tamhane_t2(data: TamhaneT2Input, params: TamhaneT2Params) -> TamhaneT2Result:
    """Run Tamhane T2 all-pairs comparisons for the resolved groups."""
    groups = _resolve_groups(data)
    if len(groups) < 2:
        raise TamhaneT2InputError("At least two groups are required for Tamhane T2 comparisons.")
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
    family_size = k * (k - 1) // 2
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
            family_size,
            missing_size_note,
        )
        for comparison_index, (index_a, index_b) in enumerate(pairs)
    ]
    result = TamhaneT2Result(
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
    result.summary = summarize_tamhane_t2(result)
    return result
