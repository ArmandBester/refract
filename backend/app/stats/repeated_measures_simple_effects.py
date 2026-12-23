"""Repeated-measures simple-effects post-hoc tests for Grouped tables.

Follows a mixed repeated-measures two-way design: one between-subjects factor
A comes from resolved group headers, one within-subjects factor B comes from
matching subcolumn titles, and rows within each Factor A group are subjects.
Subject rows with a missing or non-numeric cell in any Factor B condition are
excluded listwise within that group and counted.

The analysis reports simple main effects and pairwise simple-effect
comparisons:

- Factor B simple main effects within each Factor A group: one-way
  repeated-measures ANOVA across Factor B levels.
- Factor A simple main effects at each Factor B level: one-way between-subjects
  ANOVA across Factor A groups.
- Paired t-test comparisons of Factor B levels within each Factor A group.
- Equal-variance t-test comparisons of Factor A groups at each Factor B level.

The default ``error_term='separate'`` uses a separate error term for each group
or Factor B level and matches base R ``aov(y ~ condition + Error(subject))``,
``aov(y ~ A)``, and the corresponding t tests. ``error_term='pooled'`` uses the
mixed ANOVA error terms and matches the split-plot model ``aov(y ~ A * B +
Error(subject))`` with ``emmeans``. P-values are adjusted within each
simple-effect family. Values are divided by a power of two before computation
so extreme finite inputs stay finite.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy import stats

from app.stats.column_data import parse_numeric_column, power_of_two_scale
from app.stats.grouping import resolve_grouped_columns
from app.stats.repeated_measures_simple_effects_checks import build_checks
from app.stats.repeated_measures_simple_effects_comparisons import (
    compute_between_comparisons,
    compute_within_comparisons,
)
from app.stats.repeated_measures_simple_effects_models import (
    RepeatedMeasuresSimpleEffectsColumn,
    RepeatedMeasuresSimpleEffectsGroupOption,
    RepeatedMeasuresSimpleEffectsInput,
    RepeatedMeasuresSimpleEffectsInputError,
    RepeatedMeasuresSimpleEffectsParams,
    RepeatedMeasuresSimpleEffectsResult,
    RepeatedMeasuresSimpleEffectsRows,
    RepeatedMeasuresSimpleEffectsRowsGroup,
    SimpleEffectBetween,
    SimpleEffectWithin,
)
from app.stats.repeated_measures_simple_effects_pooled import (
    PooledErrorTerms,
    compute_pooled_error_terms,
)
from app.stats.repeated_measures_simple_effects_summary import (
    summarize_repeated_measures_simple_effects,
)

__all__ = [
    "RepeatedMeasuresSimpleEffectsColumn",
    "RepeatedMeasuresSimpleEffectsInput",
    "RepeatedMeasuresSimpleEffectsInputError",
    "RepeatedMeasuresSimpleEffectsParams",
    "RepeatedMeasuresSimpleEffectsResult",
    "compute_repeated_measures_simple_effects",
]

_ERROR_TOLERANCE = 1e-12


def _finite_or_none(value: float | None) -> float | None:
    if value is None:
        return None
    return value if math.isfinite(value) else None


def _clamped_probability(value: float | None) -> float | None:
    finite = _finite_or_none(value)
    if finite is None:
        return None
    return min(1.0, max(0.0, finite))


def _cell_status(raw: str | None) -> str:
    if raw is None or raw.strip() == "":
        return "missing"
    try:
        value = float(raw.strip())
    except ValueError:
        return "non_numeric"
    return "numeric" if math.isfinite(value) else "non_numeric"


@dataclass
class _Prepared:
    groups: list[RepeatedMeasuresSimpleEffectsGroupOption]
    factor_a_levels: list[str]
    factor_b_levels: list[str]
    rows: RepeatedMeasuresSimpleEffectsRows
    scaled_groups: list[np.ndarray]
    scale: float


def _resolve_design(
    data: RepeatedMeasuresSimpleEffectsInput,
) -> tuple[
    list[RepeatedMeasuresSimpleEffectsGroupOption],
    list[str],
    list[str],
]:
    if data.kind != "grouped":
        raise RepeatedMeasuresSimpleEffectsInputError(
            "Repeated-measures simple effects are supported for Grouped tables only."
        )
    resolved = resolve_grouped_columns(data.columns)
    if len(resolved) < 2:
        raise RepeatedMeasuresSimpleEffectsInputError("At least two Factor A levels are required.")
    factor_a_levels = [group.title for group in resolved]
    factor_b_levels: list[str] = []
    for group in resolved:
        seen: list[str] = []
        for index in group.column_indices:
            title = data.columns[index].title
            if title in seen:
                raise RepeatedMeasuresSimpleEffectsInputError(
                    "Each Factor A group must contain exactly one column per Factor B "
                    f"level; group '{group.title}' repeats '{title}'."
                )
            seen.append(title)
            if title not in factor_b_levels:
                factor_b_levels.append(title)
    if len(factor_b_levels) < 2:
        raise RepeatedMeasuresSimpleEffectsInputError("At least two Factor B levels are required.")
    groups: list[RepeatedMeasuresSimpleEffectsGroupOption] = []
    for group_index, group in enumerate(resolved):
        by_title = {data.columns[index].title: index for index in group.column_indices}
        if set(by_title) != set(factor_b_levels):
            raise RepeatedMeasuresSimpleEffectsInputError(
                "All Factor A groups must contain the same Factor B levels."
            )
        groups.append(
            RepeatedMeasuresSimpleEffectsGroupOption(
                factor_a_index=group_index,
                title=group.title,
                column_indices=[by_title[level] for level in factor_b_levels],
            )
        )
    return groups, factor_a_levels, factor_b_levels


def _prepare(data: RepeatedMeasuresSimpleEffectsInput) -> _Prepared:
    groups, factor_a_levels, factor_b_levels = _resolve_design(data)
    b = len(factor_b_levels)
    num_rows = len(data.rows)
    raw_rows_by_group: list[list[list[float]]] = []
    group_rows: list[RepeatedMeasuresSimpleEffectsRowsGroup] = []
    total_excluded = 0
    total_missing_cells = 0
    total_non_numeric_cells = 0
    total_used = 0
    for group in groups:
        parsed = [parse_numeric_column(data.rows, index) for index in group.column_indices]
        value_maps = [dict(zip(item.row_indices, item.values, strict=True)) for item in parsed]
        used_rows: list[int] = []
        group_excluded = 0
        group_missing_cells = 0
        group_non_numeric_cells = 0
        for row_index in range(num_rows):
            if all(row_index in value_map for value_map in value_maps):
                used_rows.append(row_index)
                continue
            group_excluded += 1
            row = data.rows[row_index]
            for column_index in group.column_indices:
                raw = row[column_index] if column_index < len(row) else None
                status = _cell_status(raw)
                if status == "missing":
                    group_missing_cells += 1
                elif status == "non_numeric":
                    group_non_numeric_cells += 1
        if not used_rows:
            raise RepeatedMeasuresSimpleEffectsInputError(
                f"Factor A group '{group.title}' has no complete subjects across the "
                "Factor B levels."
            )
        raw_rows_by_group.append(
            [[float(value_maps[j][row_index]) for j in range(b)] for row_index in used_rows]
        )
        group_rows.append(
            RepeatedMeasuresSimpleEffectsRowsGroup(
                factor_a_index=group.factor_a_index,
                title=group.title,
                total_rows=num_rows,
                subjects_used=len(used_rows),
                excluded_rows=group_excluded,
                excluded_missing_cells=group_missing_cells,
                excluded_non_numeric_cells=group_non_numeric_cells,
            )
        )
        total_used += len(used_rows)
        total_excluded += group_excluded
        total_missing_cells += group_missing_cells
        total_non_numeric_cells += group_non_numeric_cells

    all_values = [value for rows in raw_rows_by_group for row in rows for value in row]
    max_absolute = max([abs(value) for value in all_values] + [0.0])
    scale = power_of_two_scale(max_absolute)
    scaled_groups = [np.asarray(rows, dtype=float) / scale for rows in raw_rows_by_group]
    return _Prepared(
        groups=groups,
        factor_a_levels=factor_a_levels,
        factor_b_levels=factor_b_levels,
        rows=RepeatedMeasuresSimpleEffectsRows(
            total_rows=num_rows,
            subjects_used=total_used,
            excluded_rows=total_excluded,
            excluded_missing_cells=total_missing_cells,
            excluded_non_numeric_cells=total_non_numeric_cells,
            groups=group_rows,
        ),
        scaled_groups=scaled_groups,
        scale=scale,
    )


def _f_test(
    ss_between: float,
    ss_error: float,
    df1: int,
    df2: int,
    *,
    zero_error_note: str,
    fallback_note: str,
) -> tuple[float | None, float | None, float | None, str | None]:
    """Return F, p, partial eta squared, and an unavailable note if needed."""
    ms_between = ss_between / df1
    ms_error = ss_error / df2
    if not math.isfinite(ms_error) or ms_error <= 0.0:
        return None, None, None, zero_error_note
    candidate_f = ms_between / ms_error
    candidate_p = float(stats.f.sf(candidate_f, df1, df2))
    if not math.isfinite(candidate_f) or not math.isfinite(candidate_p):
        return None, None, None, fallback_note
    denominator = ss_between + ss_error
    partial_eta = None
    if denominator > 0.0 and math.isfinite(denominator):
        partial_eta = _finite_or_none(ss_between / denominator)
    return candidate_f, _clamped_probability(candidate_p), partial_eta, None


def _pooled_within_note(pooled: PooledErrorTerms) -> str | None:
    if pooled.df_within <= 0:
        return "The pooled within-subject error term has zero degrees of freedom"
    if pooled.ss_within <= 0.0:
        return "Pooled within-subject error variance is zero; F is undefined"
    return None


def _pooled_between_note(pooled: PooledErrorTerms) -> str | None:
    if pooled.df_between <= 0:
        return "The pooled between-subjects error term has zero degrees of freedom"
    if pooled.ss_between <= 0.0:
        return "Pooled error variance is zero; F is undefined"
    return None


def _simple_effects_b(
    prepared: _Prepared, pooled: PooledErrorTerms | None
) -> list[SimpleEffectWithin]:
    """Factor B simple main effects, one repeated-measures ANOVA per group."""
    b = len(prepared.factor_b_levels)
    scale_squared = prepared.scale * prepared.scale
    effects: list[SimpleEffectWithin] = []
    for group_index, values in enumerate(prepared.scaled_groups):
        n = int(values.shape[0])
        grand = float(np.mean(values))
        column_means = np.mean(values, axis=0)
        ss_between = float(n * np.sum((column_means - grand) ** 2))
        df1 = b - 1
        statistic: float | None = None
        p_value: float | None = None
        partial_eta: float | None = None
        if pooled is not None:
            df2 = pooled.df_within
            ss_error = pooled.ss_within
            note = _pooled_within_note(pooled)
            if note is None:
                statistic, p_value, partial_eta, note = _f_test(
                    ss_between,
                    ss_error,
                    df1,
                    df2,
                    zero_error_note="Pooled within-subject error variance is zero; F is undefined",
                    fallback_note=(
                        "The within-subject simple effect is not computable for these data"
                    ),
                )
        else:
            ss_total = float(np.sum((values - grand) ** 2))
            subject_means = np.mean(values, axis=1)
            residuals = values - subject_means[:, None] - column_means[None, :] + grand
            ss_error = float(np.sum(residuals**2))
            df2 = max(n - 1, 0) * (b - 1)
            note = None
            if n < 2:
                ss_error = 0.0
                note = (
                    "At least two complete subjects are required for the "
                    "within-subject simple effect"
                )
            elif ss_error <= _ERROR_TOLERANCE * ss_total:
                ss_error = 0.0
                note = "Within-subject error variance is zero; F is undefined"
            if note is None:
                statistic, p_value, partial_eta, note = _f_test(
                    ss_between,
                    ss_error,
                    df1,
                    df2,
                    zero_error_note="Within-subject error variance is zero; F is undefined",
                    fallback_note=(
                        "The within-subject simple effect is not computable for these data"
                    ),
                )
        effects.append(
            SimpleEffectWithin(
                factor_a_index=group_index,
                factor_a_level=prepared.factor_a_levels[group_index],
                available=statistic is not None and p_value is not None,
                n=n,
                ss_between=_finite_or_none(ss_between * scale_squared),
                ss_error=_finite_or_none(ss_error * scale_squared),
                df1=df1,
                df2=df2,
                statistic=_finite_or_none(statistic),
                p_value=p_value,
                partial_eta_squared=partial_eta,
                note=note,
            )
        )
    return effects


def _simple_effects_a(
    prepared: _Prepared, pooled: PooledErrorTerms | None
) -> list[SimpleEffectBetween]:
    """Factor A simple main effects, one between-subjects ANOVA per B level."""
    a = len(prepared.factor_a_levels)
    b = len(prepared.factor_b_levels)
    scale_squared = prepared.scale * prepared.scale
    sizes = [int(values.shape[0]) for values in prepared.scaled_groups]
    n_total = sum(sizes)
    effects: list[SimpleEffectBetween] = []
    for b_index in range(b):
        columns = [values[:, b_index] for values in prepared.scaled_groups]
        all_values = np.concatenate(columns)
        grand = float(np.mean(all_values))
        group_means = [float(np.mean(column)) for column in columns]
        ss_between = float(
            sum(
                n_g * (group_mean - grand) ** 2
                for n_g, group_mean in zip(sizes, group_means, strict=True)
            )
        )
        df1 = a - 1
        statistic: float | None = None
        p_value: float | None = None
        partial_eta: float | None = None
        if pooled is not None:
            df2 = pooled.df_between
            ss_error = pooled.ss_between
            note = _pooled_between_note(pooled)
            if note is None:
                statistic, p_value, partial_eta, note = _f_test(
                    ss_between,
                    ss_error,
                    df1,
                    df2,
                    zero_error_note="Pooled error variance is zero; F is undefined",
                    fallback_note=(
                        "The between-subjects simple effect is not computable for these data"
                    ),
                )
        else:
            ss_error = float(
                sum(
                    float(np.sum((column - group_mean) ** 2))
                    for column, group_mean in zip(columns, group_means, strict=True)
                )
            )
            ss_total = float(np.sum((all_values - grand) ** 2))
            df2 = max(n_total - a, 0)
            note = None
            if n_total - a <= 0:
                note = (
                    "More complete subjects than Factor A groups are required for the "
                    "between-subjects simple effect"
                )
            elif ss_error <= _ERROR_TOLERANCE * ss_total:
                ss_error = 0.0
                note = "Between-subjects error variance is zero; F is undefined"
            if note is None:
                statistic, p_value, partial_eta, note = _f_test(
                    ss_between,
                    ss_error,
                    df1,
                    df2,
                    zero_error_note="Between-subjects error variance is zero; F is undefined",
                    fallback_note=(
                        "The between-subjects simple effect is not computable for these data"
                    ),
                )
        effects.append(
            SimpleEffectBetween(
                factor_b_index=b_index,
                factor_b_level=prepared.factor_b_levels[b_index],
                available=statistic is not None and p_value is not None,
                n_total=n_total,
                ss_between=_finite_or_none(ss_between * scale_squared),
                ss_error=_finite_or_none(ss_error * scale_squared),
                df1=df1,
                df2=df2,
                statistic=_finite_or_none(statistic),
                p_value=p_value,
                partial_eta_squared=partial_eta,
                note=note,
            )
        )
    return effects


def compute_repeated_measures_simple_effects(
    data: RepeatedMeasuresSimpleEffectsInput, params: RepeatedMeasuresSimpleEffectsParams
) -> RepeatedMeasuresSimpleEffectsResult:
    """Run repeated-measures simple main effects and pairwise comparisons."""
    prepared = _prepare(data)
    pooled = (
        compute_pooled_error_terms(prepared.scaled_groups)
        if params.error_term == "pooled"
        else None
    )
    simple_effects_b = _simple_effects_b(prepared, pooled)
    simple_effects_a = _simple_effects_a(prepared, pooled)
    within_comparisons = compute_within_comparisons(
        prepared.scaled_groups,
        prepared.factor_a_levels,
        prepared.factor_b_levels,
        params,
        prepared.scale,
        pooled,
    )
    between_comparisons = compute_between_comparisons(
        prepared.scaled_groups,
        prepared.factor_a_levels,
        prepared.factor_b_levels,
        params,
        prepared.scale,
        pooled,
    )
    result = RepeatedMeasuresSimpleEffectsResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        factor_a_levels=prepared.factor_a_levels,
        factor_b_levels=prepared.factor_b_levels,
        groups=prepared.groups,
        rows=prepared.rows,
        simple_effects_b=simple_effects_b,
        simple_effects_a=simple_effects_a,
        within_comparisons=within_comparisons,
        between_comparisons=between_comparisons,
        checks=[],
        summary="",
    )
    result.checks = build_checks(result)
    result.summary = summarize_repeated_measures_simple_effects(result)
    return result
