"""One-way ANOVA for Column and Grouped tables.

Ordinary one-way ANOVA follows the classic equal-variance F test. Welch ANOVA
follows Welch (1951) and base R ``oneway.test(var.equal = FALSE)``. Grouped
tables use the shared replicate-pooling rules in :mod:`app.stats.grouping`.
All computations run on power-of-two scaled values so extreme finite data stays
finite; dimensionless ANOVA statistics and effect sizes are unchanged.
"""

from __future__ import annotations

import math
import warnings

import numpy as np
from scipy import stats

from app.stats.column_data import ParsedColumn, parse_numeric_column, power_of_two_scale
from app.stats.common import NormalityTest
from app.stats.grouping import parse_pooled_group, resolve_grouped_columns
from app.stats.one_way_anova_checks import build_checks
from app.stats.one_way_anova_models import (
    OneWayAnovaColumn,
    OneWayAnovaGroupOption,
    OneWayAnovaGroupSummary,
    OneWayAnovaHomogeneity,
    OneWayAnovaInput,
    OneWayAnovaInputError,
    OneWayAnovaOmnibus,
    OneWayAnovaParams,
    OneWayAnovaResult,
    OneWayAnovaTest,
)
from app.stats.one_way_anova_summary import summarize_one_way_anova

__all__ = [
    "OneWayAnovaColumn",
    "OneWayAnovaInput",
    "OneWayAnovaInputError",
    "OneWayAnovaParams",
    "OneWayAnovaResult",
    "compute_one_way_anova",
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


def _resolve_groups(data: OneWayAnovaInput) -> list[OneWayAnovaGroupOption]:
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
        raise OneWayAnovaInputError("One-way ANOVA is supported for Column and Grouped tables.")
    return [
        OneWayAnovaGroupOption(
            group_index=index,
            title=title,
            column_indices=list(column_indices),
        )
        for index, (title, column_indices) in enumerate(raw_groups)
    ]


def _parsed_groups(
    data: OneWayAnovaInput, groups: list[OneWayAnovaGroupOption]
) -> list[ParsedColumn]:
    parsed: list[ParsedColumn] = []
    for group in groups:
        if len(group.column_indices) == 1:
            parsed.append(parse_numeric_column(data.rows, group.column_indices[0]))
        else:
            parsed.append(parse_pooled_group(data.rows, group.column_indices))
    return parsed


def _group_summary(
    group: OneWayAnovaGroupOption,
    parsed: ParsedColumn,
    scaled_values: np.ndarray,
    scale: float,
) -> OneWayAnovaGroupSummary:
    n = int(scaled_values.size)
    mean = float(np.mean(scaled_values)) * scale if n >= 1 else None
    sd = float(np.std(scaled_values, ddof=1)) * scale if n >= 2 else None
    median = float(np.median(scaled_values)) * scale if n >= 1 else None
    notes: list[str] = []
    if parsed.non_numeric:
        notes.append(f"{parsed.non_numeric} non-numeric or non-finite cell(s) were ignored.")
    return OneWayAnovaGroupSummary(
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


def _sums_of_squares(
    values: list[np.ndarray],
) -> tuple[list[int], list[float], float, float, float]:
    counts = [int(value.size) for value in values]
    means = [float(np.mean(value)) for value in values]
    total = sum(counts)
    grand_mean = sum(count * mean for count, mean in zip(counts, means, strict=True)) / total
    ss_between = sum(
        count * (mean - grand_mean) ** 2 for count, mean in zip(counts, means, strict=True)
    )
    ss_within = sum(
        float(np.sum((value - mean) ** 2)) for value, mean in zip(values, means, strict=True)
    )
    return counts, means, grand_mean, ss_between, ss_within


def _unavailable_omnibus(test: OneWayAnovaTest, note: str) -> OneWayAnovaOmnibus:
    return OneWayAnovaOmnibus(available=False, method=test, note=note)


def _ordinary_anova(values: list[np.ndarray], scale: float) -> OneWayAnovaOmnibus:
    if any(value.size < 2 for value in values):
        return _unavailable_omnibus("ordinary", "Requires at least 2 numeric values in every group")
    counts, _, _, ss_between, ss_within = _sums_of_squares(values)
    k = len(values)
    df1 = k - 1
    df2 = sum(counts) - k
    ss_total = ss_between + ss_within
    ms_between = ss_between / df1
    ms_within = ss_within / df2
    if not math.isfinite(ms_within) or ms_within <= 0.0:
        return _unavailable_omnibus(
            "ordinary", "Within-group variance is zero; the F statistic is undefined"
        )
    statistic = ms_between / ms_within
    p_value = float(stats.f.sf(statistic, df1, df2))
    eta_squared = ss_between / ss_total if ss_total > 0.0 else None
    omega_squared = (
        (ss_between - df1 * ms_within) / (ss_total + ms_within)
        if ss_total + ms_within > 0.0
        else None
    )
    scale_squared = scale * scale
    return OneWayAnovaOmnibus(
        available=True,
        method="ordinary",
        statistic=_finite_or_none(statistic),
        df1=float(df1),
        df2=float(df2),
        p_value=_finite_or_none(p_value),
        ss_between=_finite_or_none(ss_between * scale_squared),
        ss_within=_finite_or_none(ss_within * scale_squared),
        ss_total=_finite_or_none(ss_total * scale_squared),
        ms_between=_finite_or_none(ms_between * scale_squared),
        ms_within=_finite_or_none(ms_within * scale_squared),
        eta_squared=_finite_or_none(eta_squared),
        omega_squared=_finite_or_none(omega_squared),
    )


def _welch_anova(values: list[np.ndarray]) -> OneWayAnovaOmnibus:
    if any(value.size < 2 for value in values):
        return _unavailable_omnibus("welch", "Requires at least 2 numeric values in every group")
    variances = [float(np.var(value, ddof=1)) for value in values]
    if any(not math.isfinite(value) or value <= 0.0 for value in variances):
        return _unavailable_omnibus("welch", "Welch ANOVA requires nonzero variance in every group")
    counts = [int(value.size) for value in values]
    means = [float(np.mean(value)) for value in values]
    k = len(values)
    weights = [count / variance for count, variance in zip(counts, variances, strict=True)]
    weight_sum = sum(weights)
    weighted_mean = (
        sum(weight * mean for weight, mean in zip(weights, means, strict=True)) / weight_sum
    )
    a_value = sum(
        weight * (mean - weighted_mean) ** 2 for weight, mean in zip(weights, means, strict=True)
    ) / (k - 1)
    b_term = sum(
        (1.0 - weight / weight_sum) ** 2 / (count - 1)
        for weight, count in zip(weights, counts, strict=True)
    )
    if not math.isfinite(b_term) or b_term <= 0.0:
        return _unavailable_omnibus(
            "welch", "Welch ANOVA degrees of freedom are not computable for these data"
        )
    b_value = 1.0 + (2.0 * (k - 2) / (k**2 - 1)) * b_term
    statistic = a_value / b_value
    df1 = float(k - 1)
    df2 = (k**2 - 1) / (3.0 * b_term)
    if not math.isfinite(statistic) or not math.isfinite(df2) or df2 <= 0.0:
        return _unavailable_omnibus(
            "welch", "Welch ANOVA statistic is not computable for these data"
        )
    p_value = float(stats.f.sf(statistic, df1, df2))
    _, _, _, ss_between, ss_within = _sums_of_squares(values)
    ss_total = ss_between + ss_within
    eta_squared = ss_between / ss_total if ss_total > 0.0 else None
    return OneWayAnovaOmnibus(
        available=True,
        method="welch",
        statistic=_finite_or_none(statistic),
        df1=df1,
        df2=_finite_or_none(df2),
        p_value=_finite_or_none(p_value),
        eta_squared=_finite_or_none(eta_squared),
        note=(
            "Omega squared is not defined for Welch ANOVA; eta squared is reported descriptively."
        ),
    )


def _bartlett_homogeneity(values: list[np.ndarray]) -> OneWayAnovaHomogeneity:
    counts = [int(value.size) for value in values]
    if any(count < 2 for count in counts):
        return OneWayAnovaHomogeneity(
            available=False,
            note="Requires at least 2 numeric values in every group",
        )
    variances = [float(np.var(value, ddof=1)) for value in values]
    if any(not math.isfinite(value) or value <= 0.0 for value in variances):
        return OneWayAnovaHomogeneity(
            available=False,
            note="Bartlett's test requires nonzero variance in every group",
        )
    k = len(values)
    total = sum(counts)
    pooled = sum(
        (count - 1) * variance for count, variance in zip(counts, variances, strict=True)
    ) / (total - k)
    if pooled <= 0.0 or not math.isfinite(pooled):
        return OneWayAnovaHomogeneity(
            available=False,
            note="Bartlett's test is not computable for these data",
        )
    numerator = (total - k) * math.log(pooled) - sum(
        (count - 1) * math.log(variance) for count, variance in zip(counts, variances, strict=True)
    )
    correction = 1.0 + (1.0 / (3.0 * (k - 1))) * (
        sum(1.0 / (count - 1) for count in counts) - 1.0 / (total - k)
    )
    statistic = numerator / correction
    if not math.isfinite(statistic) or correction <= 0.0:
        return OneWayAnovaHomogeneity(
            available=False,
            note="Bartlett's test is not computable for these data",
        )
    p_value = float(stats.chi2.sf(statistic, k - 1))
    return OneWayAnovaHomogeneity(
        available=True,
        statistic=_finite_or_none(statistic),
        df=k - 1,
        p_value=_finite_or_none(p_value),
    )


def compute_one_way_anova(data: OneWayAnovaInput, params: OneWayAnovaParams) -> OneWayAnovaResult:
    """Run ordinary or Welch one-way ANOVA for the resolved groups."""
    groups = _resolve_groups(data)
    if len(groups) < 2:
        raise OneWayAnovaInputError("At least two groups are required for one-way ANOVA.")
    parsed = _parsed_groups(data, groups)
    all_values = [value for group in parsed for value in group.values]
    max_absolute = max([abs(value) for value in all_values] + [0.0])
    scale = power_of_two_scale(max_absolute)
    scaled_values = [np.asarray(group.values, dtype=float) / scale for group in parsed]
    summaries = [
        _group_summary(group, parsed_group, scaled, scale)
        for group, parsed_group, scaled in zip(groups, parsed, scaled_values, strict=True)
    ]
    omnibus = (
        _ordinary_anova(scaled_values, scale)
        if params.test == "ordinary"
        else _welch_anova(scaled_values)
    )
    homogeneity = _bartlett_homogeneity(scaled_values)
    result = OneWayAnovaResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        groups=groups,
        group_summaries=summaries,
        omnibus=omnibus,
        homogeneity=homogeneity,
        checks=[],
        summary="",
    )
    result.checks = build_checks(result)
    result.summary = summarize_one_way_anova(result)
    return result
