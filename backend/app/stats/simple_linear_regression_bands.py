"""Confidence and prediction bands for simple linear regression graphs."""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np
from pydantic import BaseModel, Field

from app.stats.simple_linear_regression_fit import fit_linear, prediction_intervals

REGRESSION_BAND_GRID_POINTS = 100


class RegressionBandPoint(BaseModel):
    x: float
    fitted: float
    confidence_lower: float
    confidence_upper: float
    prediction_lower: float
    prediction_upper: float


class SimpleLinearRegressionBands(BaseModel):
    available: bool
    note: str | None = None
    slope: float | None = None
    intercept: float | None = None
    points: list[RegressionBandPoint] = Field(default_factory=list)


def compute_regression_bands(
    pairs: Sequence[tuple[float, float]],
    confidence_level: float,
    grid_size: int,
) -> SimpleLinearRegressionBands:
    """Compute fitted values, mean confidence bands, and prediction bands on an X grid."""
    if len(pairs) < 3:
        return SimpleLinearRegressionBands(
            available=False,
            note="At least three paired observations are required.",
        )
    xs = np.asarray([p[0] for p in pairs], dtype=float)
    ys = np.asarray([p[1] for p in pairs], dtype=float)
    if float(xs.min()) == float(xs.max()):
        return SimpleLinearRegressionBands(
            available=False,
            note="X has zero variance; regression is undefined.",
        )
    fit = fit_linear(xs, ys)
    if not math.isfinite(fit.residual_var):
        return SimpleLinearRegressionBands(
            available=False,
            note="Residual variance could not be computed.",
        )
    grid = np.linspace(float(xs.min()), float(xs.max()), grid_size)
    points = []
    for x in grid:
        intervals = prediction_intervals(fit, float(x), confidence_level)
        points.append(
            RegressionBandPoint(
                x=float(x),
                fitted=intervals.fitted,
                confidence_lower=intervals.confidence_lower,
                confidence_upper=intervals.confidence_upper,
                prediction_lower=intervals.prediction_lower,
                prediction_upper=intervals.prediction_upper,
            )
        )
    return SimpleLinearRegressionBands(
        available=True,
        slope=fit.slope,
        intercept=fit.intercept,
        points=points,
    )


__all__ = [
    "REGRESSION_BAND_GRID_POINTS",
    "RegressionBandPoint",
    "SimpleLinearRegressionBands",
    "compute_regression_bands",
]
