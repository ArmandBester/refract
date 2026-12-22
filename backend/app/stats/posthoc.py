"""Shared helpers for all-pairs post-hoc and trend analyses."""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Protocol

import numpy as np
from pydantic import BaseModel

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
    "independent_observations_check",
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
