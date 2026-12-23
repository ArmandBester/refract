"""Shared ordinary least-squares fit for simple linear regression."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class LinearFit:
    x_mean: float
    sxx: float
    syy: float
    slope: float
    intercept: float
    residuals: list[float]
    rss: float
    df: int
    residual_var: float
    residual_se: float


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
    df = len(xs) - 2
    residual_var = rss / df
    return LinearFit(
        x_mean=xbar,
        sxx=sxx,
        syy=syy,
        slope=slope,
        intercept=intercept,
        residuals=residuals,
        rss=rss,
        df=df,
        residual_var=residual_var,
        residual_se=math.sqrt(residual_var),
    )


__all__ = ["LinearFit", "fit_linear"]
