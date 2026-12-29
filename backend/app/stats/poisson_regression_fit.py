"""Poisson regression fit using a statsmodels Poisson GLM."""

from __future__ import annotations

import math
import warnings
from dataclasses import dataclass

import numpy as np
import statsmodels.api as sm
from statsmodels.tools.sm_exceptions import PerfectSeparationError

from app.stats.stable_linear_algebra import svd_scaled_basis

COMPUTE_NOTE = "Poisson regression could not be computed for these data."


@dataclass(frozen=True)
class PoissonFit:
    available: bool
    note: str | None = None
    estimates: tuple[float, ...] = ()
    standard_errors: tuple[float, ...] = ()
    log_likelihood: float | None = None
    null_log_likelihood: float | None = None
    null_deviance: float | None = None
    residual_deviance: float | None = None


def _unavailable(note: str) -> PoissonFit:
    return PoissonFit(available=False, note=note)


def fit_poisson(design: np.ndarray, response: np.ndarray) -> PoissonFit:
    """Fit a Poisson regression model with an intercept in ``design``."""
    if not (np.all(np.isfinite(design)) and np.all(np.isfinite(response))):
        return _unavailable(COMPUTE_NOTE)
    if np.any(response < 0.0):
        return _unavailable(COMPUTE_NOTE)
    if svd_scaled_basis(design) is None:
        return _unavailable("Predictor columns are collinear; Poisson regression is not available.")

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            result = sm.GLM(
                response,
                design,
                family=sm.families.Poisson(),
            ).fit(disp=False, maxiter=100, tol=1e-12)
        except PerfectSeparationError:
            return _unavailable(COMPUTE_NOTE)
        except (np.linalg.LinAlgError, ValueError, FloatingPointError):
            return _unavailable(COMPUTE_NOTE)

    converged = bool(getattr(result, "converged", True))
    estimates = np.asarray(result.params, dtype=float)
    standard_errors = np.asarray(result.bse, dtype=float)
    fitted = np.asarray(result.predict(design), dtype=float)
    if (
        not converged
        or np.any(~np.isfinite(estimates))
        or np.any(~np.isfinite(standard_errors))
        or np.any(standard_errors <= 0.0)
        or np.any(~np.isfinite(fitted))
        or np.any(fitted <= 0.0)
    ):
        return _unavailable(COMPUTE_NOTE)

    log_likelihood = float(result.llf)
    null_log_likelihood = float(result.llnull)
    null_deviance = float(result.null_deviance)
    residual_deviance = float(result.deviance)
    if not all(
        math.isfinite(value)
        for value in (log_likelihood, null_log_likelihood, null_deviance, residual_deviance)
    ):
        return _unavailable(COMPUTE_NOTE)
    return PoissonFit(
        available=True,
        estimates=tuple(float(value) for value in estimates),
        standard_errors=tuple(float(value) for value in standard_errors),
        log_likelihood=log_likelihood,
        null_log_likelihood=null_log_likelihood,
        null_deviance=null_deviance,
        residual_deviance=residual_deviance,
    )


__all__ = [
    "COMPUTE_NOTE",
    "PoissonFit",
    "fit_poisson",
]
