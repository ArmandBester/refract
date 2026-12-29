"""Shared adjusted-mean calculations for N-way ANOVA means and comparisons.

The estimates use proportional weights, matching R ``emmeans(..., weights =
"proportional")`` for a full factorial linear model. Each adjusted mean is a
weighted average of observed cell means. The weights are the observed marginal
frequencies of the factors not in the margin. Standard errors use the pooled
residual mean square and the independent cell-mean variances.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from app.stats.n_way_anova_fit import NWayAnovaPrepared
from app.stats.n_way_anova_means_models import NWayAnovaMeansInputError


@dataclass(frozen=True)
class AdjustedMeanCalculation:
    available: bool
    estimate_scaled: float | None
    variance_factor: float | None
    note: str | None


def finite_or_none(value: float | None) -> float | None:
    if value is None:
        return None
    return value if math.isfinite(value) else None


def validate_margins(margins: list[list[int]], factor_count: int) -> None:
    if not margins:
        raise NWayAnovaMeansInputError("Choose at least one margin.")
    seen: set[tuple[int, ...]] = set()
    for margin in margins:
        validate_margin_indices(
            margin,
            factor_count,
            empty_message="Each margin must select at least one factor.",
        )
        key = tuple(margin)
        if key in seen:
            raise NWayAnovaMeansInputError("Margins cannot repeat.")
        seen.add(key)


def validate_margin_indices(
    indices: list[int],
    factor_count: int,
    *,
    empty_message: str,
) -> None:
    if not indices:
        raise NWayAnovaMeansInputError(empty_message)
    for index in indices:
        if index < 0 or index >= factor_count:
            raise NWayAnovaMeansInputError(
                f"Margin factor index {index} is outside the selected factors."
            )
    if any(indices[position] >= indices[position + 1] for position in range(len(indices) - 1)):
        raise NWayAnovaMeansInputError(
            "Margin factor indices must be in increasing order without repeats."
        )


def complement_counts(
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


def full_cell_key(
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


def missing_cell_note(
    missing: tuple[int, ...],
    factor_titles: list[str],
    level_lists: list[list[str]],
) -> str:
    levels = ", ".join(
        f"{factor_titles[position]}={level_lists[position][index]}"
        for position, index in enumerate(missing)
    )
    return f"Not estimable because one or more required cells are empty (for example, {levels})."


def calculate_adjusted_mean(
    prepared: NWayAnovaPrepared,
    margin: list[int],
    margin_levels: tuple[int, ...],
    complement: list[int],
    counts: dict[tuple[int, ...], int],
    df_resid: int,
    ms_resid: float | None,
) -> AdjustedMeanCalculation:
    """Calculate one proportional-weighted adjusted mean in scaled units."""
    factor_count = len(prepared.factor_indices)
    references = [
        (
            count / prepared.n_rows_used,
            full_cell_key(factor_count, margin, margin_levels, complement, complement_key),
        )
        for complement_key, count in sorted(counts.items())
    ]
    references.sort(key=lambda item: item[1])
    missing = next(
        (full_key for _weight, full_key in references if full_key not in prepared.cells),
        None,
    )
    if missing is not None:
        return AdjustedMeanCalculation(
            available=False,
            estimate_scaled=None,
            variance_factor=None,
            note=missing_cell_note(missing, prepared.factor_titles, prepared.level_lists),
        )
    if df_resid <= 0 or ms_resid is None:
        return AdjustedMeanCalculation(
            available=False,
            estimate_scaled=None,
            variance_factor=None,
            note=(
                "Not estimable because the model has no residual degrees of "
                "freedom; confidence intervals are not available."
            ),
        )
    estimate_scaled = sum(
        weight * float(np.mean(prepared.cells[full_key])) for weight, full_key in references
    )
    variance_factor = sum(
        weight * weight / len(prepared.cells[full_key]) for weight, full_key in references
    )
    return AdjustedMeanCalculation(
        available=True,
        estimate_scaled=estimate_scaled,
        variance_factor=variance_factor,
        note=None,
    )


__all__ = [
    "AdjustedMeanCalculation",
    "calculate_adjusted_mean",
    "complement_counts",
    "finite_or_none",
    "full_cell_key",
    "missing_cell_note",
    "validate_margin_indices",
    "validate_margins",
]
