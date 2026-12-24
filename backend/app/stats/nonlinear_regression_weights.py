"""Explicit weighting choices for nonlinear regression."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np

WeightChoice = Literal[
    "none",
    "inverse_y",
    "inverse_y_squared",
    "inverse_x_squared",
]


@dataclass(frozen=True)
class WeightedRows:
    xs: np.ndarray
    ys: np.ndarray
    weights: np.ndarray
    weighted_out_pairs: int


def weighted_out_note(count: int) -> str:
    """Describe rows excluded because no positive finite weight exists."""
    return (
        f"{count} row(s) were excluded because their weight is undefined "
        "for the selected weighting."
    )


def apply_weights(
    choice: WeightChoice, xs: np.ndarray, ys: np.ndarray
) -> WeightedRows:
    """Return rows with positive finite weights for the selected choice."""
    xs_array = np.asarray(xs, dtype=float)
    ys_array = np.asarray(ys, dtype=float)
    if choice == "none":
        return WeightedRows(
            xs=xs_array,
            ys=ys_array,
            weights=np.ones(xs_array.size, dtype=float),
            weighted_out_pairs=0,
        )
    weights = np.ones(xs_array.size, dtype=float)
    if choice == "inverse_x_squared":
        valid = np.isfinite(xs_array) & (xs_array != 0.0)
        with np.errstate(divide="ignore", over="ignore", invalid="ignore"):
            weights[valid] = 1.0 / (xs_array[valid] ** 2)
    else:
        valid = np.isfinite(ys_array) & (ys_array > 0.0)
        with np.errstate(divide="ignore", over="ignore", invalid="ignore"):
            if choice == "inverse_y":
                weights[valid] = 1.0 / ys_array[valid]
            else:
                weights[valid] = 1.0 / (ys_array[valid] ** 2)
    valid = valid & np.isfinite(weights) & (weights > 0.0)
    count = int(xs_array.size - np.count_nonzero(valid))
    return WeightedRows(
        xs=xs_array[valid],
        ys=ys_array[valid],
        weights=weights[valid],
        weighted_out_pairs=count,
    )


def weighted_fit_stats(
    ys: np.ndarray, residuals: np.ndarray, weights: np.ndarray
) -> tuple[float, float | None]:
    """Return weighted RSS and weighted R squared around the weighted mean."""
    rss = float(np.sum(weights * residuals**2))
    weighted_mean = float(np.sum(weights * ys) / np.sum(weights))
    tss = float(np.sum(weights * (ys - weighted_mean) ** 2))
    return rss, (1.0 - rss / tss if tss > 0.0 else None)


__all__ = [
    "WeightChoice",
    "WeightedRows",
    "apply_weights",
    "weighted_fit_stats",
    "weighted_out_note",
]
