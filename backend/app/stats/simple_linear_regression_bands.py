"""Confidence and prediction bands for simple linear regression graphs."""

from __future__ import annotations

import math
from collections.abc import Sequence

import numpy as np
from pydantic import BaseModel, Field
from scipy import stats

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
    confidence_level: float
    slope: float | None = None
    intercept: float | None = None
    residual_degrees_of_freedom: int | None = None
    residual_standard_error: float | None = None
    points: list[RegressionBandPoint] = Field(default_factory=list)


def compute_regression_bands(
    pairs: Sequence[tuple[float, float]],
    confidence_level: float,
    grid_size: int,
) -> SimpleLinearRegressionBands:
    """Compute fitted values, mean confidence bands, and prediction bands on an X grid."""
    if not (0.0 < confidence_level < 1.0):
        raise ValueError("confidence_level must be between 0 and 1 (exclusive).")
    if grid_size < 2:
        raise ValueError("grid_size must be at least 2.")
    if len(pairs) < 3:
        return SimpleLinearRegressionBands(
            available=False,
            note="At least three paired observations are required.",
            confidence_level=confidence_level,
        )
    xs = np.asarray([p[0] for p in pairs], dtype=float)
    ys = np.asarray([p[1] for p in pairs], dtype=float)
    xbar = float(xs.mean())
    ybar = float(ys.mean())
    sxx = float(np.sum((xs - xbar) ** 2))
    if sxx <= 0.0:
        return SimpleLinearRegressionBands(
            available=False,
            note="X has zero variance; regression is undefined.",
            confidence_level=confidence_level,
        )
    sxy = float(np.sum((xs - xbar) * (ys - ybar)))
    slope = sxy / sxx
    intercept = ybar - slope * xbar
    residuals = ys - (intercept + slope * xs)
    rss = float(np.sum(residuals**2))
    df = len(pairs) - 2
    residual_var = rss / df
    if residual_var < 0.0 or not math.isfinite(residual_var):
        return SimpleLinearRegressionBands(
            available=False,
            note="Residual variance could not be computed.",
            confidence_level=confidence_level,
        )
    residual_se = math.sqrt(residual_var)
    t_crit = float(stats.t.ppf((1.0 + confidence_level) / 2.0, df))
    grid = np.linspace(float(xs.min()), float(xs.max()), grid_size)
    fitted = intercept + slope * grid
    leverage = 1.0 / len(pairs) + (grid - xbar) ** 2 / sxx
    mean_half_width = t_crit * np.sqrt(residual_var * leverage)
    prediction_half_width = t_crit * np.sqrt(residual_var * (1.0 + leverage))
    points = [
        RegressionBandPoint(
            x=float(grid[index]),
            fitted=float(fitted[index]),
            confidence_lower=float(fitted[index] - mean_half_width[index]),
            confidence_upper=float(fitted[index] + mean_half_width[index]),
            prediction_lower=float(fitted[index] - prediction_half_width[index]),
            prediction_upper=float(fitted[index] + prediction_half_width[index]),
        )
        for index in range(grid_size)
    ]
    return SimpleLinearRegressionBands(
        available=True,
        confidence_level=confidence_level,
        slope=float(slope),
        intercept=float(intercept),
        residual_degrees_of_freedom=df,
        residual_standard_error=residual_se,
        points=points,
    )


__all__ = [
    "REGRESSION_BAND_GRID_POINTS",
    "RegressionBandPoint",
    "SimpleLinearRegressionBands",
    "compute_regression_bands",
]
