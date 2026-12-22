"""Two-group comparisons for Column and Grouped tables.

Column tables treat every column as one group. Grouped tables reuse the
replicate-pooling rules from :mod:`app.stats.grouping`: columns sharing a
non-blank ``group`` header form one group in first-appearance order, and each
ungrouped column is its own group. Unpaired tests pool each selected group's
numeric values independently. Paired tests (``paired_t`` and ``wilcoxon``)
align observations by table row; they require each selected group to resolve
to a single column and use only rows with numeric values in both columns.
"""

from __future__ import annotations

import math
import warnings

import numpy as np
from scipy import stats

from app.stats.column_data import ParsedColumn, parse_numeric_column, power_of_two_scale
from app.stats.common import NormalityTest
from app.stats.grouping import (
    parse_pooled_group,
    resolve_grouped_columns,
)
from app.stats.two_group_checks import build_checks
from app.stats.two_group_models import (
    GroupOption,
    GroupSummaryResult,
    PairedResult,
    TwoGroupColumn,
    TwoGroupInput,
    TwoGroupInputError,
    TwoGroupParams,
    TwoGroupResult,
    TwoGroupTestResult,
)
from app.stats.two_group_nonparametric import kolmogorov_smirnov, mann_whitney
from app.stats.two_group_summary import summarize_two_group
from app.stats.two_group_tests import paired_t, paired_wilcoxon, unpaired_t

__all__ = [
    "TwoGroupColumn",
    "TwoGroupInput",
    "TwoGroupInputError",
    "TwoGroupParams",
    "TwoGroupResult",
    "compute_two_group",
]

_PAIRED_TESTS = frozenset({"paired_t", "wilcoxon"})
_TESTS_REQUIRING_TWO_PER_GROUP = frozenset({"student_t", "welch_t"})


def _finite_or_none(value: float | None) -> float | None:
    if value is None:
        return None
    return value if math.isfinite(value) else None


def _rescale(value: float | None, scale: float) -> float | None:
    if value is None:
        return None
    return _finite_or_none(value * scale)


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


def _resolve_groups(data: TwoGroupInput) -> list[GroupOption]:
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
        raise TwoGroupInputError(
            "Two-group comparisons are supported for Column and Grouped tables."
        )
    return [
        GroupOption(
            group_index=index,
            title=title,
            column_indices=list(column_indices),
        )
        for index, (title, column_indices) in enumerate(raw_groups)
    ]


def _selected_groups(
    groups: list[GroupOption], params: TwoGroupParams
) -> tuple[GroupOption, GroupOption]:
    if len(groups) < 2:
        raise TwoGroupInputError("At least two groups are required for a two-group comparison.")
    for field_name, index in (("group_a", params.group_a), ("group_b", params.group_b)):
        if index >= len(groups):
            raise TwoGroupInputError(
                f"{field_name} = {index} is out of range; this table has {len(groups)} groups."
            )
    return groups[params.group_a], groups[params.group_b]


def _pooled_parsed(data: TwoGroupInput, group: GroupOption) -> ParsedColumn:
    return parse_pooled_group(data.rows, group.column_indices)


def _group_summary(
    group: GroupOption,
    parsed: ParsedColumn,
    scaled_values: np.ndarray,
    scale: float,
    *,
    paired_note: str | None = None,
) -> GroupSummaryResult:
    n = int(scaled_values.size)
    mean = float(np.mean(scaled_values)) * scale if n >= 1 else None
    sd = float(np.std(scaled_values, ddof=1)) * scale if n >= 2 else None
    median = float(np.median(scaled_values)) * scale if n >= 1 else None
    notes: list[str] = []
    if parsed.non_numeric:
        notes.append(f"{parsed.non_numeric} non-numeric or non-finite cell(s) were ignored.")
    if paired_note is not None:
        notes.append(paired_note)
    return GroupSummaryResult(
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


def _cell_status(raw: str | None) -> str:
    if raw is None or raw.strip() == "":
        return "missing"
    try:
        value = float(raw.strip())
    except ValueError:
        return "non_numeric"
    return "numeric" if math.isfinite(value) else "non_numeric"


def _paired_columns(
    data: TwoGroupInput,
    group_a: GroupOption,
    group_b: GroupOption,
) -> tuple[
    ParsedColumn,
    ParsedColumn,
    np.ndarray,
    np.ndarray,
    PairedResult,
    float,
]:
    for label, group in (("group_a", group_a), ("group_b", group_b)):
        if len(group.column_indices) != 1:
            raise TwoGroupInputError(
                f"Paired tests require each selected group to resolve to a single column; "
                f"{label} '{group.title}' contains {len(group.column_indices)} columns. "
                "Choose ungrouped columns or use an unpaired test."
            )
    index_a = group_a.column_indices[0]
    index_b = group_b.column_indices[0]
    parsed_a = parse_numeric_column(data.rows, index_a)
    parsed_b = parse_numeric_column(data.rows, index_b)
    values_a_by_row = dict(zip(parsed_a.row_indices, parsed_a.values, strict=True))
    values_b_by_row = dict(zip(parsed_b.row_indices, parsed_b.values, strict=True))

    x_raw: list[float] = []
    y_raw: list[float] = []
    excluded_rows = 0
    excluded_missing_cells = 0
    excluded_non_numeric_cells = 0
    for row_index in range(len(data.rows)):
        value_a = values_a_by_row.get(row_index)
        value_b = values_b_by_row.get(row_index)
        if value_a is not None and value_b is not None:
            x_raw.append(value_a)
            y_raw.append(value_b)
            continue
        excluded_rows += 1
        row = data.rows[row_index]
        raw_a = row[index_a] if index_a < len(row) else None
        raw_b = row[index_b] if index_b < len(row) else None
        for raw in (raw_a, raw_b):
            status = _cell_status(raw)
            if status == "missing":
                excluded_missing_cells += 1
            elif status == "non_numeric":
                excluded_non_numeric_cells += 1

    max_absolute = max([abs(value) for value in x_raw + y_raw] + [0.0])
    scale = power_of_two_scale(max_absolute)
    x_scaled = np.asarray(x_raw, dtype=float) / scale
    y_scaled = np.asarray(y_raw, dtype=float) / scale
    differences_scaled = x_scaled - y_scaled
    n_pairs = int(differences_scaled.size)
    mean_difference = float(np.mean(differences_scaled)) * scale if n_pairs >= 1 else None
    sd_difference = float(np.std(differences_scaled, ddof=1)) * scale if n_pairs >= 2 else None
    median_difference = float(np.median(differences_scaled)) * scale if n_pairs >= 1 else None
    paired = PairedResult(
        total_rows=len(data.rows),
        pairs_used=n_pairs,
        excluded_rows=excluded_rows,
        excluded_missing_cells=excluded_missing_cells,
        excluded_non_numeric_cells=excluded_non_numeric_cells,
        mean_difference=_finite_or_none(mean_difference),
        sd_difference=_finite_or_none(sd_difference),
        median_difference=_finite_or_none(median_difference),
        normality=_normality(differences_scaled),
    )
    return parsed_a, parsed_b, x_scaled, y_scaled, paired, scale


def _rescale_test_result(result: TwoGroupTestResult, scale: float) -> TwoGroupTestResult:
    return result.model_copy(
        update={
            "estimate": _rescale(result.estimate, scale),
            "ci_lower": _rescale(result.ci_lower, scale),
            "ci_upper": _rescale(result.ci_upper, scale),
        }
    )


def _run_unpaired(
    data: TwoGroupInput,
    groups: list[GroupOption],
    group_a: GroupOption,
    group_b: GroupOption,
    params: TwoGroupParams,
) -> TwoGroupResult:
    parsed_a = _pooled_parsed(data, group_a)
    parsed_b = _pooled_parsed(data, group_b)
    max_absolute = max([abs(value) for value in parsed_a.values + parsed_b.values] + [0.0])
    scale = power_of_two_scale(max_absolute)
    x = np.asarray(parsed_a.values, dtype=float) / scale
    y = np.asarray(parsed_b.values, dtype=float) / scale
    summary_a = _group_summary(group_a, parsed_a, x, scale)
    summary_b = _group_summary(group_b, parsed_b, y, scale)
    if params.test in {"student_t", "welch_t"}:
        result = unpaired_t(x, y, params)
    elif params.test == "mann_whitney":
        result = mann_whitney(x, y, params)
    else:
        result = kolmogorov_smirnov(x, y, params)
    test_result = _rescale_test_result(result, scale)
    return TwoGroupResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        groups=groups,
        group_a=summary_a,
        group_b=summary_b,
        paired=None,
        test=test_result,
        checks=[],
        summary="",
    )


def _run_paired(
    data: TwoGroupInput,
    groups: list[GroupOption],
    group_a: GroupOption,
    group_b: GroupOption,
    params: TwoGroupParams,
) -> TwoGroupResult:
    parsed_a, parsed_b, x, y, paired, scale = _paired_columns(data, group_a, group_b)
    differences = x - y
    pair_note = f"Summary uses the {paired.pairs_used} complete pair(s)."
    summary_a = _group_summary(group_a, parsed_a, x, scale, paired_note=pair_note)
    summary_b = _group_summary(group_b, parsed_b, y, scale, paired_note=pair_note)
    if params.test == "paired_t":
        result = paired_t(differences, params)
    else:
        result = paired_wilcoxon(differences, params)
    test_result = _rescale_test_result(result, scale)
    return TwoGroupResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        groups=groups,
        group_a=summary_a,
        group_b=summary_b,
        paired=paired,
        test=test_result,
        checks=[],
        summary="",
    )


def compute_two_group(data: TwoGroupInput, params: TwoGroupParams) -> TwoGroupResult:
    """Run the selected two-group comparison on a Column or Grouped table."""
    groups = _resolve_groups(data)
    group_a, group_b = _selected_groups(groups, params)
    if params.test in _PAIRED_TESTS:
        result = _run_paired(data, groups, group_a, group_b, params)
    else:
        result = _run_unpaired(data, groups, group_a, group_b, params)
    result.checks = build_checks(result)
    result.summary = summarize_two_group(result)
    return result
