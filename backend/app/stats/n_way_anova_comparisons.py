"""Pairwise and simple-effect comparisons after N-way ANOVA.

Estimates are differences between proportional-weighted model-adjusted means.
Holm adjusted p-values are computed within each by group, and confidence
intervals are plain (not adjusted for multiple comparisons). Non-estimable
comparisons are returned as unavailable rows with notes and are excluded from
the adjustment family.
"""

from __future__ import annotations

import math
from itertools import combinations, product
from typing import Any

from scipy import stats

from app.stats.n_way_anova_comparisons_checks import build_comparisons_checks
from app.stats.n_way_anova_comparisons_models import (
    NWayAnovaAdjustmentSummary,
    NWayAnovaComparison,
    NWayAnovaComparisonRequest,
    NWayAnovaComparisonsFactor,
    NWayAnovaComparisonsInputError,
    NWayAnovaComparisonsParams,
    NWayAnovaComparisonsResult,
)
from app.stats.n_way_anova_comparisons_summary import summarize_n_way_anova_comparisons
from app.stats.n_way_anova_fit import (
    NWayAnovaPrepared,
    fit_n_way_anova,
    prepare_n_way_anova,
)
from app.stats.n_way_anova_means_core import (
    AdjustedMeanCalculation,
    calculate_adjusted_mean,
    complement_counts,
    finite_or_none,
)
from app.stats.n_way_anova_models import NWayAnovaInput
from app.stats.p_adjust import adjust_p_values

__all__ = [
    "MAX_COMPARISONS",
    "NWayAnovaAdjustmentSummary",
    "NWayAnovaComparison",
    "NWayAnovaComparisonRequest",
    "NWayAnovaComparisonsFactor",
    "NWayAnovaComparisonsInputError",
    "NWayAnovaComparisonsParams",
    "NWayAnovaComparisonsResult",
    "compute_n_way_anova_comparisons",
]

MAX_COMPARISONS = 10_000


def _validate_indices(
    indices: list[int],
    factor_count: int,
    *,
    label: str,
    empty_message: str | None,
) -> None:
    if not indices:
        if empty_message is not None:
            raise NWayAnovaComparisonsInputError(empty_message)
        return
    for index in indices:
        if index < 0 or index >= factor_count:
            raise NWayAnovaComparisonsInputError(
                f"{label} factor index {index} is outside the selected factors."
            )
    if any(indices[position] >= indices[position + 1] for position in range(len(indices) - 1)):
        raise NWayAnovaComparisonsInputError(
            f"{label} factor indices must be in increasing order without repeats."
        )


def _validate_requests(
    requests: list[NWayAnovaComparisonRequest],
    factor_count: int,
    level_counts: list[int],
) -> None:
    if not requests:
        raise NWayAnovaComparisonsInputError("Choose at least one comparison request.")
    seen: set[tuple[tuple[int, ...], tuple[int, ...]]] = set()
    total = 0
    for request in requests:
        _validate_indices(
            request.margin,
            factor_count,
            label="Margin",
            empty_message="Each margin must select at least one factor.",
        )
        _validate_indices(
            request.by,
            factor_count,
            label="By",
            empty_message=None,
        )
        overlap = set(request.margin) & set(request.by)
        if overlap:
            raise NWayAnovaComparisonsInputError("Margin and by factor indices cannot overlap.")
        key = (tuple(request.margin), tuple(request.by))
        if key in seen:
            raise NWayAnovaComparisonsInputError("Comparison requests cannot repeat.")
        seen.add(key)
        margin_grid = math.prod(level_counts[position] for position in request.margin)
        by_groups = math.prod(level_counts[position] for position in request.by)
        total += math.comb(margin_grid, 2) * by_groups
    if total > MAX_COMPARISONS:
        raise NWayAnovaComparisonsInputError(
            f"The selected requests create {total} comparisons, over the limit "
            f"of {MAX_COMPARISONS}. Select fewer factors or smaller margins."
        )


def _unavailable_note(first: AdjustedMeanCalculation, second: AdjustedMeanCalculation) -> str:
    notes: list[str] = []
    for calculation in (first, second):
        if calculation.note and calculation.note not in notes:
            notes.append(calculation.note)
    return "Comparison is not estimable. " + " ".join(notes)


def _family_key(
    request_index: int, by_level_indices: tuple[int, ...]
) -> tuple[int, tuple[int, ...]]:
    return (request_index, by_level_indices)


def _emmeans_level_combos(ranges: list[range]) -> list[tuple[int, ...]]:
    """Return level combinations in emmeans grid order (first factor fastest)."""
    if not ranges:
        return [()]
    return [tuple(reversed(combo)) for combo in product(*reversed(ranges))]


def _build_request_comparisons(
    prepared: NWayAnovaPrepared,
    request_index: int,
    request: NWayAnovaComparisonRequest,
    df_resid: int,
    ms_resid: float | None,
    scale: float,
    t_critical: float,
    comparison_index_start: int,
) -> tuple[list[NWayAnovaComparison], list[tuple[tuple[int, tuple[int, ...]], list[int]]]]:
    factor_count = len(prepared.factor_indices)
    full_margin = sorted([*request.margin, *request.by])
    complement, counts = complement_counts(factor_count, full_margin, prepared.cells)
    source = " x ".join(prepared.factor_titles[position] for position in request.margin)
    by_source = (
        " x ".join(prepared.factor_titles[position] for position in request.by)
        if request.by
        else None
    )
    margin_level_ranges = [
        range(len(prepared.level_lists[position])) for position in request.margin
    ]
    by_level_ranges = [range(len(prepared.level_lists[position])) for position in request.by]
    by_groups = _emmeans_level_combos(by_level_ranges)
    margin_combos = _emmeans_level_combos(margin_level_ranges)

    comparisons: list[NWayAnovaComparison] = []
    families: list[tuple[tuple[int, tuple[int, ...]], list[int]]] = []
    comparison_index = comparison_index_start
    for by_levels in by_groups:
        by_level_indices = list(by_levels)
        by_level_names = [
            prepared.level_lists[position][level]
            for position, level in zip(request.by, by_levels, strict=True)
        ]
        calculations: list[AdjustedMeanCalculation] = []
        for margin_levels in margin_combos:
            combined_levels = [0] * len(full_margin)
            for position, level in zip(request.margin, margin_levels, strict=True):
                combined_levels[full_margin.index(position)] = level
            for position, level in zip(request.by, by_levels, strict=True):
                combined_levels[full_margin.index(position)] = level
            calculations.append(
                calculate_adjusted_mean(
                    prepared,
                    full_margin,
                    tuple(combined_levels),
                    complement,
                    counts,
                    df_resid,
                    ms_resid,
                )
            )
        family_indices: list[int] = []
        for first_index, second_index in combinations(range(len(margin_combos)), 2):
            margin_a = margin_combos[first_index]
            margin_b = margin_combos[second_index]
            levels_a = [
                prepared.level_lists[position][level]
                for position, level in zip(request.margin, margin_a, strict=True)
            ]
            levels_b = [
                prepared.level_lists[position][level]
                for position, level in zip(request.margin, margin_b, strict=True)
            ]
            first = calculations[first_index]
            second = calculations[second_index]
            base: dict[str, Any] = {
                "comparison_index": comparison_index,
                "request_index": request_index,
                "source": source,
                "by_source": by_source,
                "margin": list(request.margin),
                "by": list(request.by),
                "margin_level_indices_a": list(margin_a),
                "margin_level_indices_b": list(margin_b),
                "margin_levels_a": levels_a,
                "margin_levels_b": levels_b,
                "by_level_indices": by_level_indices,
                "by_levels": by_level_names,
            }
            comparison_index += 1
            if not first.available or not second.available:
                comparisons.append(
                    NWayAnovaComparison(
                        **base,
                        available=False,
                        note=_unavailable_note(first, second),
                    )
                )
                continue
            assert first.estimate_scaled is not None and second.estimate_scaled is not None
            assert first.variance_factor is not None and second.variance_factor is not None
            assert ms_resid is not None
            estimate_scaled = first.estimate_scaled - second.estimate_scaled
            variance_factor = first.variance_factor + second.variance_factor
            standard_error_scaled = math.sqrt(ms_resid * variance_factor)
            estimate = estimate_scaled * scale
            standard_error = standard_error_scaled * scale
            if standard_error > 0 and math.isfinite(standard_error):
                t_statistic = estimate / standard_error
                p_value = float(2.0 * stats.t.sf(abs(t_statistic), df_resid))
            else:
                t_statistic = None
                p_value = None
            ci_lower = estimate - t_critical * standard_error
            ci_upper = estimate + t_critical * standard_error
            comparisons.append(
                NWayAnovaComparison(
                    **base,
                    available=True,
                    estimate=finite_or_none(estimate),
                    standard_error=finite_or_none(standard_error),
                    df=float(df_resid),
                    t_statistic=finite_or_none(t_statistic),
                    p_value=finite_or_none(p_value),
                    ci_lower=finite_or_none(ci_lower),
                    ci_upper=finite_or_none(ci_upper),
                )
            )
            family_indices.append(comparison_index - 1)
        families.append((_family_key(request_index, tuple(by_levels)), family_indices))
    return comparisons, families


def compute_n_way_anova_comparisons(
    data: NWayAnovaInput, params: NWayAnovaComparisonsParams
) -> NWayAnovaComparisonsResult:
    prepared = prepare_n_way_anova(data, params.response_column, params.factor_columns)
    level_counts = [len(levels) for levels in prepared.level_lists]
    _validate_requests(params.requests, len(prepared.factor_indices), level_counts)
    fit = fit_n_way_anova(prepared)
    scale = prepared.scale
    df_resid = fit.df_resid
    ms_resid = fit.ms_resid

    factors = [
        NWayAnovaComparisonsFactor(
            column_index=column_index,
            column=title,
            levels=levels,
        )
        for column_index, title, levels in zip(
            prepared.factor_indices,
            prepared.factor_titles,
            prepared.level_lists,
            strict=True,
        )
    ]

    t_critical = (
        float(stats.t.ppf(1.0 - (1.0 - params.confidence_level) / 2.0, df_resid))
        if df_resid > 0
        else float("nan")
    )
    comparisons: list[NWayAnovaComparison] = []
    families: list[tuple[tuple[int, tuple[int, ...]], list[int]]] = []
    for request_index, request in enumerate(params.requests):
        request_comparisons, request_families = _build_request_comparisons(
            prepared,
            request_index,
            request,
            df_resid,
            ms_resid,
            scale,
            t_critical,
            len(comparisons),
        )
        comparisons.extend(request_comparisons)
        families.extend(request_families)

    max_family_size = 0
    for _key, indices in families:
        available_indices = [index for index in indices if comparisons[index].available]
        max_family_size = max(max_family_size, len(available_indices))
        raw_p_values: list[float] = []
        p_indices: list[int] = []
        for index in available_indices:
            p_value = comparisons[index].p_value
            if p_value is not None:
                raw_p_values.append(p_value)
                p_indices.append(index)
        adjusted = adjust_p_values(raw_p_values, "holm")
        for index, adjusted_value in zip(p_indices, adjusted, strict=True):
            comparisons[index].p_value_adjusted = finite_or_none(adjusted_value)

    total_comparisons = len(comparisons)
    unavailable_comparisons = sum(1 for comparison in comparisons if not comparison.available)
    residual_ms = finite_or_none(ms_resid * scale * scale) if ms_resid is not None else None
    result = NWayAnovaComparisonsResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        response_column=prepared.response_index,
        response_title=prepared.response_title,
        factors=factors,
        n_rows_used=prepared.n_rows_used,
        n_rows_excluded=prepared.n_rows_excluded,
        residual_df=float(df_resid),
        residual_ms=residual_ms,
        comparisons=comparisons,
        adjustment=NWayAnovaAdjustmentSummary(
            method=params.adjustment,
            total_comparisons=total_comparisons,
            available_comparisons=total_comparisons - unavailable_comparisons,
            unavailable_comparisons=unavailable_comparisons,
            family_count=len(families),
            max_family_size=max_family_size,
        ),
        checks=[],
        summary="",
    )
    result.checks = build_comparisons_checks(result)
    result.summary = summarize_n_way_anova_comparisons(result)
    return result
