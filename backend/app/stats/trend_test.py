"""Post-test for trend after an ordinary (equal-variance) one-way ANOVA.

Column tables treat every column as one group. Grouped tables reuse the
replicate-pooling rules in :mod:`app.stats.grouping`. Groups are ordered as
resolved and assigned equally spaced scores ``0, 1, ..., k - 1``. The test fits
a weighted linear trend of group means on those scores using the pooled
within-group mean square, and also reports deviation from linearity. Values are
divided by a power of two before computation so extreme finite data stays
finite; scale-dependent outputs are multiplied back afterwards.
"""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from app.stats.column_data import ParsedColumn, parse_numeric_column, power_of_two_scale
from app.stats.common import bartlett_homogeneity, shapiro_wilk
from app.stats.grouping import parse_pooled_group, resolve_grouped_columns
from app.stats.trend_test_checks import build_checks
from app.stats.trend_test_models import (
    TrendTestAnova,
    TrendTestColumn,
    TrendTestGroupOption,
    TrendTestGroupSummary,
    TrendTestInput,
    TrendTestInputError,
    TrendTestLinearity,
    TrendTestParams,
    TrendTestResult,
    TrendTestTrend,
)
from app.stats.trend_test_summary import summarize_trend_test

__all__ = [
    "TrendTestColumn",
    "TrendTestInput",
    "TrendTestInputError",
    "TrendTestParams",
    "TrendTestResult",
    "compute_trend_test",
]


def _finite_or_none(value: float | None) -> float | None:
    if value is None:
        return None
    return value if math.isfinite(value) else None


def _resolve_groups(data: TrendTestInput) -> list[TrendTestGroupOption]:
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
        raise TrendTestInputError("Trend test is supported for Column and Grouped tables.")
    return [
        TrendTestGroupOption(
            group_index=index,
            title=title,
            column_indices=list(column_indices),
        )
        for index, (title, column_indices) in enumerate(raw_groups)
    ]


def _parsed_groups(data: TrendTestInput, groups: list[TrendTestGroupOption]) -> list[ParsedColumn]:
    parsed: list[ParsedColumn] = []
    for group in groups:
        if len(group.column_indices) == 1:
            parsed.append(parse_numeric_column(data.rows, group.column_indices[0]))
        else:
            parsed.append(parse_pooled_group(data.rows, group.column_indices))
    return parsed


def _group_summary(
    group: TrendTestGroupOption,
    parsed: ParsedColumn,
    scaled_values: np.ndarray,
    scale: float,
) -> TrendTestGroupSummary:
    n = int(scaled_values.size)
    mean = float(np.mean(scaled_values)) * scale if n >= 1 else None
    sd = float(np.std(scaled_values, ddof=1)) * scale if n >= 2 else None
    median = float(np.median(scaled_values)) * scale if n >= 1 else None
    notes: list[str] = []
    if parsed.non_numeric:
        notes.append(f"{parsed.non_numeric} non-numeric or non-finite cell(s) were ignored.")
    return TrendTestGroupSummary(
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


def compute_trend_test(data: TrendTestInput, params: TrendTestParams) -> TrendTestResult:
    """Run the post-test for linear trend for the resolved groups."""
    groups = _resolve_groups(data)
    if len(groups) < 2:
        raise TrendTestInputError("At least two groups are required for the trend test.")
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
    trend = TrendTestTrend(available=False)
    linearity = TrendTestLinearity(available=False)

    if any(size < 2 for size in sizes):
        note = "Every group requires at least 2 numeric values"
    else:
        means = [float(np.mean(values)) for values in scaled_values]
        ss_within = sum(
            float(np.sum((values - mean) ** 2))
            for values, mean in zip(scaled_values, means, strict=True)
        )
        mse_val = ss_within / df
        if not math.isfinite(mse_val) or mse_val <= 0.0:
            note = "Within-group variance is zero; trend test is undefined"
        else:
            mse = mse_val
            scores = np.arange(k, dtype=float)
            weights = np.asarray(sizes, dtype=float)
            mean_values = np.asarray(means, dtype=float)
            xbar = float(np.sum(weights * scores) / total_n)
            ybar = float(np.sum(weights * mean_values) / total_n)
            sxx = float(np.sum(weights * (scores - xbar) ** 2))
            sxy = float(np.sum(weights * (scores - xbar) * (mean_values - ybar)))
            slope = sxy / sxx
            ss_between = float(np.sum(weights * (mean_values - ybar) ** 2))
            ss_linear = min(ss_between, sxy * sxy / sxx)
            standard_error = math.sqrt(mse / sxx)
            t_statistic = slope / standard_error
            p_value = min(
                1.0,
                max(0.0, 2.0 * float(stats.t.sf(abs(t_statistic), df))),
            )
            t_critical = float(stats.t.isf((1.0 - params.confidence_level) / 2.0, df))
            half_width = t_critical * standard_error
            r_squared = ss_linear / ss_between if ss_between > 0.0 else None
            if not math.isfinite(p_value) or not math.isfinite(t_statistic):
                note = "Trend test is not computable for these data"
            else:
                trend = TrendTestTrend(
                    available=True,
                    slope=_finite_or_none(slope * scale),
                    standard_error=_finite_or_none(standard_error * scale),
                    t_statistic=_finite_or_none(t_statistic),
                    df=df,
                    p_value=_finite_or_none(p_value),
                    rejected=p_value <= params.alpha,
                    ci_lower=_finite_or_none((slope - half_width) * scale),
                    ci_upper=_finite_or_none((slope + half_width) * scale),
                    r_squared=_finite_or_none(r_squared),
                    ss_linear=_finite_or_none(ss_linear * scale * scale),
                )
                if k >= 3:
                    df_nonlinear = k - 2
                    ss_nonlinear = max(0.0, ss_between - ss_linear)
                    f_statistic = (ss_nonlinear / df_nonlinear) / mse
                    p_nonlinear = min(
                        1.0,
                        max(0.0, float(stats.f.sf(f_statistic, df_nonlinear, df))),
                    )
                    linearity = TrendTestLinearity(
                        available=True,
                        ss=_finite_or_none(ss_nonlinear * scale * scale),
                        df=df_nonlinear,
                        f_statistic=_finite_or_none(f_statistic),
                        p_value=_finite_or_none(p_nonlinear),
                        rejected=p_nonlinear <= params.alpha,
                    )
                else:
                    linearity = TrendTestLinearity(
                        available=False,
                        note="Requires at least 3 groups for deviation from linearity",
                    )

    if note is not None:
        trend = TrendTestTrend(available=False, note=note)
        linearity = TrendTestLinearity(available=False, note=note)
        mse = None
    anova = TrendTestAnova(
        available=note is None,
        mse=_finite_or_none(mse * scale * scale) if mse is not None else None,
        df=df if note is None else None,
        total_n=total_n,
        num_groups=k,
        note=note,
    )
    result = TrendTestResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        groups=groups,
        group_summaries=summaries,
        anova=anova,
        homogeneity=homogeneity,
        trend=trend,
        linearity=linearity,
        checks=[],
        summary="",
    )
    result.checks = build_checks(result)
    result.summary = summarize_trend_test(result)
    return result
