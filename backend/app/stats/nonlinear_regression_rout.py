"""ROUT robust nonlinear fit (Motulsky & Brown, 2006)."""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
from scipy.optimize import least_squares

from app.stats.rout_common import rsdr

MAX_ROUT_ITERATIONS = 200
ROUT_CONVERGENCE = 1e-9
ROUT_STEP_TOLERANCE = 1e-12

ResidualFunction = Callable[[np.ndarray], np.ndarray | None]


class _RobustFailure(Exception):
    """Raised internally when a trial parameter set gives a non-finite residual."""


@dataclass(frozen=True)
class RobustNonlinearFit:
    available: bool
    theta: tuple[float, ...] = ()
    rsdr: float | None = None
    note: str | None = None


def _evaluate(residual: ResidualFunction, theta: np.ndarray) -> np.ndarray | None:
    try:
        values = residual(theta)
    except (ValueError, FloatingPointError, np.linalg.LinAlgError):
        return None
    if values is None:
        return None
    array = np.asarray(values, dtype=float)
    if not bool(np.all(np.isfinite(array))):
        return None
    return array


def robust_nonlinear_fit(
    residual: ResidualFunction,
    theta0: np.ndarray,
    lower: np.ndarray,
    upper: np.ndarray,
    n: int,
    k: int,
) -> RobustNonlinearFit:
    """Fit a nonlinear curve under the Lorentzian merit function with IRLS.

    Each step holds RSDR fixed, weights residuals by ``1 / (1 + (r / RSDR)^2)``,
    and solves the weighted nonlinear least-squares problem with the same bounds
    and optimizer settings as the ordinary fit.
    """
    if k <= 0:
        return RobustNonlinearFit(
            available=False,
            note="ROUT outlier detection requires at least one fitted parameter.",
        )
    theta = np.asarray(theta0, dtype=float).copy()
    converged = False
    for _ in range(MAX_ROUT_ITERATIONS):
        residuals = _evaluate(residual, theta)
        if residuals is None:
            return RobustNonlinearFit(
                available=False,
                note="The curve could not be evaluated with these data and starting values.",
            )
        spread = rsdr(residuals, n, k)
        if not math.isfinite(spread) or spread <= 0.0:
            return RobustNonlinearFit(
                available=False,
                note="ROUT robust fitting is not available because the robust spread is zero.",
            )
        weights = 1.0 / (1.0 + (residuals / spread) ** 2)
        sqrt_weights = np.sqrt(weights)

        def weighted(z: np.ndarray, factor: np.ndarray = sqrt_weights) -> np.ndarray:
            values = _evaluate(residual, z)
            if values is None:
                raise _RobustFailure
            return np.asarray(factor * values, dtype=float)

        try:
            result = least_squares(
                weighted,
                theta,
                bounds=(lower, upper),
                method="trf",
                ftol=ROUT_STEP_TOLERANCE,
                xtol=ROUT_STEP_TOLERANCE,
                gtol=ROUT_STEP_TOLERANCE,
                max_nfev=5000,
            )
        except (_RobustFailure, ValueError, FloatingPointError, np.linalg.LinAlgError):
            return RobustNonlinearFit(
                available=False,
                note="The robust fit could not be computed with these data.",
            )
        if not bool(result.success):
            return RobustNonlinearFit(
                available=False,
                note=(
                    "The robust fit did not converge. Check that the equation matches "
                    "the data, or try other starting values."
                ),
            )
        new_theta = np.asarray(result.x, dtype=float)
        change = float(np.max(np.abs(new_theta - theta)))
        scale = max(1.0, float(np.max(np.abs(new_theta))))
        theta = new_theta
        if change <= ROUT_CONVERGENCE * scale:
            converged = True
            break
    if not converged:
        return RobustNonlinearFit(
            available=False,
            note="The robust fit did not converge within the iteration limit.",
        )
    final_residuals = _evaluate(residual, theta)
    if final_residuals is None:
        return RobustNonlinearFit(
            available=False,
            note="The robust fit did not produce finite residuals.",
        )
    final_spread = rsdr(final_residuals, n, k)
    if not math.isfinite(final_spread) or final_spread <= 0.0:
        return RobustNonlinearFit(
            available=False,
            note="ROUT robust fitting is not available because the robust spread is zero.",
        )
    return RobustNonlinearFit(
        available=True,
        theta=tuple(float(value) for value in theta),
        rsdr=float(final_spread),
    )


__all__ = ["MAX_ROUT_ITERATIONS", "ROUT_CONVERGENCE", "RobustNonlinearFit", "robust_nonlinear_fit"]
