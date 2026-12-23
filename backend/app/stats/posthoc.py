"""Shared helpers for all-pairs post-hoc and trend analyses."""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Protocol

import numpy as np
from pydantic import BaseModel
from scipy import optimize, stats

from app.stats.column_data import ParsedColumn, parse_numeric_column, power_of_two_scale
from app.stats.common import AssumptionCheck, CheckStatus, NormalityTest, shapiro_wilk
from app.stats.grouping import (
    GroupedColumnLike,
    parse_pooled_group,
    resolve_grouped_columns,
)

__all__ = [
    "GroupOptionLike",
    "GroupSummaryLike",
    "build_group_summaries",
    "finite_or_none",
    "hedges_g_effect",
    "independent_observations_check",
    "noncentral_t_interval",
    "normality_check",
    "numeric_data_check",
    "parse_groups",
    "resolve_groups",
    "sample_size_check",
    "scale_groups",
]


class GroupOptionLike(Protocol):
    group_index: int
    title: str
    column_indices: list[int]


class GroupSummaryLike(Protocol):
    title: str
    n: int
    non_numeric: int
    normality: NormalityTest


def finite_or_none(value: float | None) -> float | None:
    return value if value is not None and math.isfinite(value) else None


def resolve_groups[ModelT: BaseModel](
    kind: str,
    columns: Sequence[GroupedColumnLike],
    option_cls: type[ModelT],
    analysis_name: str,
    error_cls: type[Exception],
) -> list[ModelT]:
    """Resolve Column or Grouped columns into the analysis group option model."""
    raw_groups: list[tuple[str, tuple[int, ...]]]
    if kind == "column":
        raw_groups = [
            (column.title.strip() or f"Column {index + 1}", (index,))
            for index, column in enumerate(columns)
        ]
    elif kind == "grouped":
        raw_groups = [
            (group.title, group.column_indices) for group in resolve_grouped_columns(columns)
        ]
    else:
        raise error_cls(f"{analysis_name} is supported for Column and Grouped tables.")
    return [
        option_cls.model_validate(
            {
                "group_index": index,
                "title": title,
                "column_indices": list(column_indices),
            }
        )
        for index, (title, column_indices) in enumerate(raw_groups)
    ]


def parse_groups(
    rows: list[list[str | None]],
    groups: Sequence[GroupOptionLike],
) -> list[ParsedColumn]:
    parsed: list[ParsedColumn] = []
    for group in groups:
        if len(group.column_indices) == 1:
            parsed.append(parse_numeric_column(rows, group.column_indices[0]))
        else:
            parsed.append(parse_pooled_group(rows, group.column_indices))
    return parsed


def scale_groups(parsed: Sequence[ParsedColumn]) -> tuple[list[np.ndarray], float]:
    max_absolute = max(
        (abs(value) for group in parsed for value in group.values),
        default=0.0,
    )
    scale = power_of_two_scale(max_absolute)
    return [np.asarray(group.values, dtype=float) / scale for group in parsed], scale


def build_group_summaries[ModelT: BaseModel](
    summary_cls: type[ModelT],
    groups: Sequence[GroupOptionLike],
    parsed: Sequence[ParsedColumn],
    scaled_values: Sequence[np.ndarray],
    scale: float,
) -> list[ModelT]:
    summaries: list[ModelT] = []
    for group, parsed_group, scaled in zip(groups, parsed, scaled_values, strict=True):
        n = int(scaled.size)
        notes: list[str] = []
        if parsed_group.non_numeric:
            notes.append(
                f"{parsed_group.non_numeric} non-numeric or non-finite cell(s) were ignored."
            )
        summaries.append(
            summary_cls.model_validate(
                {
                    "group_index": group.group_index,
                    "title": group.title,
                    "column_indices": group.column_indices,
                    "n": n,
                    "missing": parsed_group.missing,
                    "non_numeric": parsed_group.non_numeric,
                    "mean": finite_or_none(float(np.mean(scaled)) * scale if n >= 1 else None),
                    "sd": finite_or_none(float(np.std(scaled, ddof=1)) * scale if n >= 2 else None),
                    "variance": finite_or_none(
                        float(np.var(scaled, ddof=1)) * scale * scale if n >= 2 else None
                    ),
                    "median": finite_or_none(float(np.median(scaled)) * scale if n >= 1 else None),
                    "normality": shapiro_wilk(scaled),
                    "notes": notes,
                }
            )
        )
    return summaries


def _solve_ncp(t_statistic: float, df: float, target: float) -> float | None:
    def objective(ncp: float) -> float:
        return float(stats.nct.cdf(t_statistic, df, ncp)) - target

    low, high = -1.0, 1.0
    try:
        while objective(low) <= 0.0 and low > -1e4:
            low *= 2.0
        while objective(high) >= 0.0 and high < 1e4:
            high *= 2.0
        if objective(low) <= 0.0 or objective(high) >= 0.0:
            return None
        value = float(optimize.brentq(objective, low, high, xtol=1e-12, rtol=1e-12))
    except (ValueError, RuntimeError):
        return None
    return value if math.isfinite(value) else None


def noncentral_t_interval(
    t_statistic: float, df: float, confidence_level: float
) -> tuple[float | None, float | None]:
    """Return noncentral-t bounds for the standardized effect parameter."""
    alpha = 1.0 - confidence_level
    delta_lower = _solve_ncp(t_statistic, df, 1.0 - alpha / 2.0)
    delta_upper = _solve_ncp(t_statistic, df, alpha / 2.0)
    return finite_or_none(delta_lower), finite_or_none(delta_upper)


def hedges_g_effect(
    mean_difference: float,
    n_a: int,
    n_b: int,
    variance_a: float,
    variance_b: float,
    confidence_level: float,
) -> tuple[float | None, float | None, float | None]:
    """Return Hedges' g and its noncentral-t confidence interval for one pair."""
    if n_a < 2 or n_b < 2:
        return None, None, None
    df = n_a + n_b - 2
    pooled_variance = ((n_a - 1) * variance_a + (n_b - 1) * variance_b) / df
    if not math.isfinite(pooled_variance) or pooled_variance <= 0.0:
        return None, None, None
    d = mean_difference / math.sqrt(pooled_variance)
    correction = 1.0 - 3.0 / (4.0 * df - 1.0)
    g = d * correction
    n_effective = n_a * n_b / (n_a + n_b)
    t_statistic = d * math.sqrt(n_effective)
    delta_lower, delta_upper = noncentral_t_interval(t_statistic, df, confidence_level)
    if delta_lower is None or delta_upper is None:
        return finite_or_none(g), None, None
    return (
        finite_or_none(g),
        finite_or_none(delta_lower / math.sqrt(n_effective) * correction),
        finite_or_none(delta_upper / math.sqrt(n_effective) * correction),
    )


def numeric_data_check(groups: Sequence[GroupSummaryLike]) -> AssumptionCheck:
    affected = [group for group in groups if group.non_numeric]
    if affected:
        details = ", ".join(f'"{group.title}" ({group.non_numeric})' for group in affected)
        return AssumptionCheck(
            name="Numeric data",
            status="warning",
            detail=f"Non-numeric or non-finite cells were ignored in: {details}.",
        )
    return AssumptionCheck(
        name="Numeric data",
        status="passed",
        detail="All non-empty cells across the selected groups were numeric and finite.",
    )


def sample_size_check(
    groups: Sequence[GroupSummaryLike],
    analysis_name: str,
) -> AssumptionCheck:
    small = [group for group in groups if group.n < 2]
    if not small:
        return AssumptionCheck(
            name="At least 2 numeric values per group",
            status="passed",
            detail="Every group has at least 2 numeric values.",
        )
    zero = [group for group in small if group.n == 0]
    status: CheckStatus = "failed" if zero else "warning"
    details = ", ".join(f'"{group.title}" (n = {group.n})' for group in small)
    return AssumptionCheck(
        name="At least 2 numeric values per group",
        status=status,
        detail=(
            f"Groups with fewer than 2 numeric values: {details}. "
            f"The {analysis_name} requires at least 2 values in every group."
        ),
    )


def normality_check(
    groups: Sequence[GroupSummaryLike],
    alpha: float,
    analysis_name: str,
) -> AssumptionCheck:
    available = [group for group in groups if group.normality.available]
    if not available:
        return AssumptionCheck(
            name="Approximately normal data",
            status="not_applicable",
            detail="No Shapiro-Wilk normality test was available for any group.",
        )
    rejected = [
        group.title
        for group in available
        if group.normality.p_value is not None and group.normality.p_value < alpha
    ]
    if rejected:
        names = ", ".join(f'"{title}"' for title in rejected)
        return AssumptionCheck(
            name="Approximately normal data",
            status="warning",
            detail=(
                f"Shapiro-Wilk rejected normality at alpha = {alpha} for: "
                f"{names}. The {analysis_name} may be unreliable for those groups; "
                "consider a rank-based approach."
            ),
        )
    return AssumptionCheck(
        name="Approximately normal data",
        status="passed",
        detail=(
            f"No Shapiro-Wilk rejection at alpha = {alpha} among the "
            f"{len(available)} group(s) where normality could be tested."
        ),
    )


def independent_observations_check(analysis_name: str) -> AssumptionCheck:
    return AssumptionCheck(
        name="Independent observations",
        status="not_applicable",
        detail=(
            f"The {analysis_name} assumes independent observations within and "
            "between groups. This cannot be tested automatically; verify it "
            "matches the experimental design."
        ),
    )
