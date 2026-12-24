"""Interpolation of unknown X values with delta-method confidence intervals."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from scipy.optimize import brentq

from app.stats.nonlinear_regression_uncertainty import (
    GRADIENT_RELATIVE_STEP,
    numeric_jacobian,
)

INTERPOLATION_SCAN_POINTS = 1001
ROOT_TOLERANCE = 1e-12
ROOT_DEDUP_RELATIVE = 1e-9
MAX_INTERPOLATION_TARGETS = 20

CurveFunction = Callable[[np.ndarray, np.ndarray], np.ndarray]


@dataclass(frozen=True)
class InterpolationPoint:
    target_y: float
    x: float
    ci_lower: float | None = None
    ci_upper: float | None = None


def _evaluate(function: CurveFunction, xs: np.ndarray, theta: np.ndarray) -> np.ndarray:
    return np.asarray(function(np.asarray(xs, dtype=float), theta), dtype=float)


def _find_roots(
    function: CurveFunction,
    grid: np.ndarray,
    curve: np.ndarray,
    theta: np.ndarray,
    target: float,
) -> list[float]:
    delta = curve - target
    roots: list[float] = []
    for x_value, value in zip(grid, delta, strict=True):
        if math.isfinite(float(value)) and float(value) == 0.0:
            roots.append(float(x_value))
    for index in range(grid.size - 1):
        left = float(delta[index])
        right = float(delta[index + 1])
        if not (math.isfinite(left) and math.isfinite(right)):
            continue
        if left == 0.0 or right == 0.0 or left * right >= 0.0:
            continue
        lower = float(grid[index])
        upper = float(grid[index + 1])

        def residual(x_value: float) -> float:
            return float(
                _evaluate(function, np.asarray([x_value], dtype=float), theta)[0]
            ) - target

        try:
            root = brentq(residual, lower, upper, xtol=ROOT_TOLERANCE)
        except (ValueError, RuntimeError, FloatingPointError):
            continue
        if math.isfinite(root):
            roots.append(float(root))
    roots.sort()
    unique: list[float] = []
    for root in roots:
        tolerance = ROOT_DEDUP_RELATIVE * max(1.0, abs(root))
        if not unique or abs(root - unique[-1]) > tolerance:
            unique.append(root)
    return unique


def _interpolation_interval(
    function: CurveFunction,
    root: float,
    theta: np.ndarray,
    covariance: np.ndarray | None,
    t_critical: float,
) -> tuple[float | None, float | None]:
    if covariance is None or theta.size == 0 or covariance.shape[0] != theta.size:
        return None, None
    try:
        x_step = GRADIENT_RELATIVE_STEP * max(1.0, abs(root))
        plus = float(_evaluate(function, np.asarray([root + x_step]), theta)[0])
        minus = float(_evaluate(function, np.asarray([root - x_step]), theta)[0])
        slope = (plus - minus) / (2.0 * x_step)
        gradient = numeric_jacobian(
            lambda vector: _evaluate(
                function, np.asarray([root], dtype=float), vector
            ),
            theta,
        )
        if not (math.isfinite(slope) and slope != 0.0):
            return None, None
        if not bool(np.all(np.isfinite(gradient))):
            return None, None
        variance = float((gradient @ covariance @ gradient.T)[0, 0])
        if not math.isfinite(variance):
            return None, None
        width = t_critical * math.sqrt(max(variance, 0.0)) / abs(slope)
        if not math.isfinite(width):
            return None, None
        return root - width, root + width
    except (ValueError, FloatingPointError, np.linalg.LinAlgError):
        return None, None


def interpolate_curve(
    function: CurveFunction,
    x_min: float,
    x_max: float,
    theta: np.ndarray,
    covariance: np.ndarray | None,
    t_critical: float,
    targets: list[float],
) -> list[InterpolationPoint]:
    """Solve curve(X) = target for X and add delta-method intervals."""
    if not targets:
        return []
    if not (math.isfinite(x_min) and math.isfinite(x_max)) or x_max <= x_min:
        return []
    theta_array = np.asarray(theta, dtype=float)
    grid = np.linspace(x_min, x_max, INTERPOLATION_SCAN_POINTS)
    curve = _evaluate(function, grid, theta_array)
    results: list[InterpolationPoint] = []
    for target in targets:
        for root in _find_roots(function, grid, curve, theta_array, float(target)):
            lower, upper = _interpolation_interval(
                function, root, theta_array, covariance, t_critical
            )
            results.append(
                InterpolationPoint(
                    target_y=float(target),
                    x=root,
                    ci_lower=lower,
                    ci_upper=upper,
                )
            )
    return results


__all__ = [
    "INTERPOLATION_SCAN_POINTS",
    "InterpolationPoint",
    "MAX_INTERPOLATION_TARGETS",
    "ROOT_DEDUP_RELATIVE",
    "ROOT_TOLERANCE",
    "interpolate_curve",
]
