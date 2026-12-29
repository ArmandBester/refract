"""Model-adjusted means with confidence intervals after N-way ANOVA.

The estimates use proportional weights, matching R ``emmeans(..., weights =
"proportional")`` for a full factorial linear model. Each adjusted mean is a
weighted average of observed cell means. The weights are the observed marginal
frequencies of the factors not in the requested margin. Standard errors use the
pooled residual mean square and the independent cell-mean variances.
"""

from __future__ import annotations

import math
from itertools import product

import numpy as np
from scipy import stats

from app.stats.n_way_anova_fit import fit_n_way_anova, prepare_n_way_anova
from app.stats.n_way_anova_means_checks import build_means_checks
from app.stats.n_way_anova_means_models import (
    NWayAnovaAdjustedMean,
    NWayAnovaMeansFactor,
    NWayAnovaMeansInputError,
    NWayAnovaMeansParams,
    NWayAnovaMeansResult,
)
from app.stats.n_way_anova_means_summary import summarize_n_way_anova_means
from app.stats.n_way_anova_models import NWayAnovaInput

__all__ = [
    "NWayAnovaAdjustedMean",
    "NWayAnovaMeansFactor",
    "NWayAnovaMeansInputError",
    "NWayAnovaMeansParams",
    "NWayAnovaMeansResult",
    "compute_n_way_anova_means",
]


def _finite_or_none(value: float | None) -> float | None:
    if value is None:
        return None
    return value if math.isfinite(value) else None


def _validate_margins(margins: list[list[int]], factor_count: int) -> None:
    if not margins:
        raise NWayAnovaMeansInputError("Choose at least one margin.")
    seen: set[tuple[int, ...]] = set()
    for margin in margins:
        if not margin:
            raise NWayAnovaMeansInputError("Each margin must select at least one factor.")
        for index in margin:
            if index < 0 or index >= factor_count:
                raise NWayAnovaMeansInputError(
                    f"Margin factor index {index} is outside the selected factors."
                )
        if any(margin[position] >= margin[position + 1] for position in range(len(margin) - 1)):
            raise NWayAnovaMeansInputError(
                "Margin factor indices must be in increasing order without repeats."
            )
        key = tuple(margin)
        if key in seen:
            raise NWayAnovaMeansInputError("Margins cannot repeat.")
        seen.add(key)


def _complement_counts(
    factor_count: int,
    margin: list[int],
    cells: dict[tuple[int, ...], list[float]],
) -> tuple[list[int], dict[tuple[int, ...], int]]:
    complement = [position for position in range(factor_count) if position not in margin]
    counts: dict[tuple[int, ...], int] = {}
    for cell_key, values in cells.items():
        complement_key = tuple(cell_key[position] for position in complement)
        counts[complement_key] = counts.get(complement_key, 0) + len(values)
    return complement, counts


def _full_cell_key(
    factor_count: int,
    margin: list[int],
    margin_levels: tuple[int, ...],
    complement: list[int],
    complement_key: tuple[int, ...],
) -> tuple[int, ...]:
    full = [0] * factor_count
    for position, level in zip(margin, margin_levels, strict=True):
        full[position] = level
    for position, level in zip(complement, complement_key, strict=True):
        full[position] = level
    return tuple(full)


def _missing_cell_note(
    missing: tuple[int, ...],
    factor_titles: list[str],
    level_lists: list[list[str]],
) -> str:
    levels = ", ".join(
        f"{factor_titles[position]}={level_lists[position][index]}"
        for position, index in enumerate(missing)
    )
    return f"Not estimable because one or more required cells are empty (for example, {levels})."


def compute_n_way_anova_means(
    data: NWayAnovaInput, params: NWayAnovaMeansParams
) -> NWayAnovaMeansResult:
    prepared = prepare_n_way_anova(data, params.response_column, params.factor_columns)
    _validate_margins(params.margins, len(prepared.factor_indices))
    fit = fit_n_way_anova(prepared)
    scale = prepared.scale
    df_resid = fit.df_resid
    ms_resid = fit.ms_resid

    factors = [
        NWayAnovaMeansFactor(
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

    means: list[NWayAnovaAdjustedMean] = []
    for margin_index, margin in enumerate(params.margins):
        complement, complement_counts = _complement_counts(
            len(prepared.factor_indices), margin, prepared.cells
        )
        source = " x ".join(prepared.factor_titles[position] for position in margin)
        margin_level_ranges = [range(len(prepared.level_lists[position])) for position in margin]
        for margin_levels in product(*margin_level_ranges):
            level_indices = list(margin_levels)
            level_names = [
                prepared.level_lists[position][level]
                for position, level in zip(margin, margin_levels, strict=True)
            ]
            references = [
                (
                    count / prepared.n_rows_used,
                    _full_cell_key(
                        len(prepared.factor_indices),
                        margin,
                        margin_levels,
                        complement,
                        complement_key,
                    ),
                )
                for complement_key, count in sorted(complement_counts.items())
            ]
            references.sort(key=lambda item: item[1])
            missing = next(
                (full_key for _weight, full_key in references if full_key not in prepared.cells),
                None,
            )
            if missing is not None:
                means.append(
                    NWayAnovaAdjustedMean(
                        margin_index=margin_index,
                        source=source,
                        factor_indices=list(margin),
                        level_indices=level_indices,
                        levels=level_names,
                        available=False,
                        note=_missing_cell_note(
                            missing, prepared.factor_titles, prepared.level_lists
                        ),
                    )
                )
                continue
            if df_resid <= 0 or ms_resid is None:
                means.append(
                    NWayAnovaAdjustedMean(
                        margin_index=margin_index,
                        source=source,
                        factor_indices=list(margin),
                        level_indices=level_indices,
                        levels=level_names,
                        available=False,
                        note=(
                            "Not estimable because the model has no residual degrees of "
                            "freedom; confidence intervals are not available."
                        ),
                    )
                )
                continue

            estimate_scaled = sum(
                weight * float(np.mean(prepared.cells[full_key])) for weight, full_key in references
            )
            variance_factor = sum(
                weight * weight / len(prepared.cells[full_key]) for weight, full_key in references
            )
            standard_error_scaled = math.sqrt(ms_resid * variance_factor)
            estimate = estimate_scaled * scale
            standard_error = standard_error_scaled * scale
            t_critical = float(stats.t.ppf(1.0 - (1.0 - params.confidence_level) / 2.0, df_resid))
            ci_lower = estimate - t_critical * standard_error
            ci_upper = estimate + t_critical * standard_error
            means.append(
                NWayAnovaAdjustedMean(
                    margin_index=margin_index,
                    source=source,
                    factor_indices=list(margin),
                    level_indices=level_indices,
                    levels=level_names,
                    available=True,
                    estimate=_finite_or_none(estimate),
                    standard_error=_finite_or_none(standard_error),
                    df=float(df_resid),
                    ci_lower=_finite_or_none(ci_lower),
                    ci_upper=_finite_or_none(ci_upper),
                )
            )

    residual_ms = _finite_or_none(ms_resid * scale * scale) if ms_resid is not None else None
    result = NWayAnovaMeansResult(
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
        means=means,
        checks=[],
        summary="",
    )
    result.checks = build_means_checks(result)
    result.summary = summarize_n_way_anova_means(result)
    return result
