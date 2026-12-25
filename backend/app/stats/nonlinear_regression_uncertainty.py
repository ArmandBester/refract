"""Confidence bands and residual points for nonlinear regression fits."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from functools import partial

import numpy as np

from app.stats.nonlinear_regression_equations import (
    NonlinearEquation,
    evaluate_equation,
)

GRADIENT_RELATIVE_STEP = 1e-6


@dataclass(frozen=True)
class BandPoint:
    x: float
    lower: float
    upper: float


@dataclass(frozen=True)
class ResidualPoint:
    x: float
    fitted: float
    residual: float
    standardized_residual: float


def numeric_jacobian(
    function: Callable[[np.ndarray], np.ndarray],
    theta: np.ndarray,
) -> np.ndarray:
    """Return a central-difference Jacobian of a vector function."""
    base = np.asarray(theta, dtype=float)
    rows = int(function(base).size)
    jacobian = np.empty((rows, int(base.size)), dtype=float)
    for column in range(int(base.size)):
        step = GRADIENT_RELATIVE_STEP * max(1.0, abs(float(base[column])))
        plus = base.copy()
        minus = base.copy()
        plus[column] += step
        minus[column] -= step
        jacobian[:, column] = (
            np.asarray(function(plus), dtype=float) - np.asarray(function(minus), dtype=float)
        ) / (2.0 * step)
    return jacobian


def band_points_from_gradient(
    grid: np.ndarray,
    curve: np.ndarray,
    gradient: np.ndarray,
    covariance: np.ndarray | None,
    t_critical: float,
    extra_variance: float = 0.0,
) -> list[BandPoint]:
    """Return delta-method limits from a curve gradient, plus optional extra variance."""
    if covariance is None or gradient.shape[1] == 0:
        return []
    try:
        variance = np.einsum("ij,jk,ik->i", gradient, covariance, gradient)
    except (ValueError, FloatingPointError, np.linalg.LinAlgError):
        return []
    if not (
        bool(np.all(np.isfinite(gradient)))
        and bool(np.all(np.isfinite(variance)))
        and bool(np.all(np.isfinite(curve)))
    ):
        return []
    half_width = t_critical * np.sqrt(np.maximum(variance, 0.0) + extra_variance)
    if not bool(np.all(np.isfinite(half_width))):
        return []
    return [
        BandPoint(
            x=float(grid_x),
            lower=float(curve_y - width),
            upper=float(curve_y + width),
        )
        for grid_x, curve_y, width in zip(grid, curve, half_width, strict=True)
    ]


def band_points_for_function(
    function: Callable[[np.ndarray], np.ndarray],
    grid: np.ndarray,
    curve: np.ndarray,
    theta: np.ndarray,
    covariance: np.ndarray | None,
    t_critical: float,
    extra_variance: float = 0.0,
) -> list[BandPoint]:
    """Return delta-method limits for a curve function of theta."""
    if covariance is None:
        return []
    try:
        gradient = numeric_jacobian(function, theta)
    except (ValueError, FloatingPointError, np.linalg.LinAlgError):
        return []
    return band_points_from_gradient(grid, curve, gradient, covariance, t_critical, extra_variance)


def curve_function(
    equation: NonlinearEquation,
    values: dict[str, float],
    free_names: list[str],
    evaluator: Callable[[np.ndarray, dict[str, float]], np.ndarray] | None = None,
) -> Callable[[np.ndarray, np.ndarray], np.ndarray]:
    """Return a curve evaluator with free parameters replaced by theta."""

    def evaluate(xs: np.ndarray, theta_vector: np.ndarray) -> np.ndarray:
        trial = dict(values)
        for name, value in zip(free_names, theta_vector, strict=True):
            trial[name] = float(value)
        if evaluator is not None:
            return evaluator(xs, trial)
        return evaluate_equation(equation, xs, trial)

    return evaluate


def confidence_band_points(
    equation: NonlinearEquation,
    grid: np.ndarray,
    curve: np.ndarray,
    values: dict[str, float],
    free_names: list[str],
    covariance: np.ndarray | None,
    t_critical: float,
    extra_variance: float = 0.0,
    evaluator: Callable[[np.ndarray, dict[str, float]], np.ndarray] | None = None,
) -> list[BandPoint]:
    """Return delta-method limits for a separate fit curve."""
    if covariance is None or not free_names:
        return []
    theta = np.asarray([values[name] for name in free_names], dtype=float)
    evaluate = curve_function(equation, values, free_names, evaluator)
    return band_points_for_function(
        partial(evaluate, grid), grid, curve, theta, covariance, t_critical, extra_variance
    )


def residual_points(
    xs: np.ndarray,
    ys: np.ndarray,
    residuals: np.ndarray,
    residual_se: float,
    *,
    diagnostic_residuals: np.ndarray | None = None,
) -> list[ResidualPoint]:
    """Return observed-X residual points with standardized residuals."""
    source = residuals if diagnostic_residuals is None else diagnostic_residuals
    return [
        ResidualPoint(
            x=float(x_value),
            fitted=float(y_value - residual),
            residual=float(residual),
            standardized_residual=(float(diagnostic / residual_se) if residual_se > 0.0 else 0.0),
        )
        for x_value, y_value, residual, diagnostic in zip(xs, ys, residuals, source, strict=True)
    ]


__all__ = [
    "BandPoint",
    "GRADIENT_RELATIVE_STEP",
    "ResidualPoint",
    "band_points_for_function",
    "band_points_from_gradient",
    "confidence_band_points",
    "curve_function",
    "numeric_jacobian",
    "residual_points",
]
