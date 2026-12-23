"""Shared ordinary least-squares fit for simple linear regression."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy import stats


@dataclass(frozen=True)
class LinearFit:
    x_mean: float
    sxx: float
    syy: float
    slope: float
    intercept: float
    residuals: list[float]
    rss: float
    n: int
    df: int
    residual_var: float
    residual_se: float


@dataclass(frozen=True)
class PredictionIntervals:
    fitted: float
    confidence_lower: float
    confidence_upper: float
    prediction_lower: float
    prediction_upper: float


def fit_linear(xs: np.ndarray, ys: np.ndarray) -> LinearFit:
    """Fit y = intercept + slope*x by ordinary least squares for non-constant X."""
    xbar = float(xs.mean())
    ybar = float(ys.mean())
    sxx = float(np.sum((xs - xbar) ** 2))
    syy = float(np.sum((ys - ybar) ** 2))
    sxy = float(np.sum((xs - xbar) * (ys - ybar)))
    slope = sxy / sxx
    intercept = ybar - slope * xbar
    residuals_array = ys - (intercept + slope * xs)
    residuals = [float(value) for value in residuals_array]
    rss = float(np.sum(residuals_array**2))
    n = len(xs)
    df = n - 2
    residual_var = rss / df
    return LinearFit(
        x_mean=xbar,
        sxx=sxx,
        syy=syy,
        slope=slope,
        intercept=intercept,
        residuals=residuals,
        rss=rss,
        n=n,
        df=df,
        residual_var=residual_var,
        residual_se=math.sqrt(residual_var),
    )


def leverage_at(fit: LinearFit, x: float) -> float:
    """Leverage for one observation X value."""
    return 1.0 / fit.n + (x - fit.x_mean) ** 2 / fit.sxx


def prediction_intervals(
    fit: LinearFit,
    x: float,
    confidence_level: float,
) -> PredictionIntervals:
    """Fitted value, mean confidence interval, and new-observation interval at X."""
    h = leverage_at(fit, x)
    fitted = fit.intercept + fit.slope * x
    t_crit = float(stats.t.ppf((1.0 + confidence_level) / 2.0, fit.df))
    mean_half_width = t_crit * math.sqrt(fit.residual_var * h)
    prediction_half_width = t_crit * math.sqrt(fit.residual_var * (1.0 + h))
    return PredictionIntervals(
        fitted=fitted,
        confidence_lower=fitted - mean_half_width,
        confidence_upper=fitted + mean_half_width,
        prediction_lower=fitted - prediction_half_width,
        prediction_upper=fitted + prediction_half_width,
    )


__all__ = [
    "LinearFit",
    "PredictionIntervals",
    "fit_linear",
    "leverage_at",
    "prediction_intervals",
]
