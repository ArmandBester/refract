"""Maximum-likelihood logistic fit using statsmodels Logit."""

from __future__ import annotations

import math
import warnings
from dataclasses import dataclass

import numpy as np
import statsmodels.api as sm
from statsmodels.tools.sm_exceptions import PerfectSeparationError

SEPARATION_NOTE = (
    "Possible complete or quasi-complete separation; logistic regression is not available."
)
COMPUTE_NOTE = "Logistic regression could not be computed for these data."
PROBABILITY_LIMIT = 1e-8


@dataclass(frozen=True)
class LogisticFit:
    available: bool
    note: str | None = None
    estimates: tuple[float, ...] = ()
    standard_errors: tuple[float, ...] = ()
    log_likelihood: float | None = None
    null_log_likelihood: float | None = None


def _unavailable(note: str) -> LogisticFit:
    return LogisticFit(available=False, note=note)


def fit_logistic(design: np.ndarray, response: np.ndarray) -> LogisticFit:
    """Fit a binary logistic model with an intercept included in ``design``."""
    if not (np.all(np.isfinite(design)) and np.all(np.isfinite(response))):
        return _unavailable(COMPUTE_NOTE)
    try:
        rank = np.linalg.matrix_rank(design)
    except np.linalg.LinAlgError:
        return _unavailable(COMPUTE_NOTE)
    if rank < design.shape[1]:
        return _unavailable(
            "Predictor columns are collinear; logistic regression is not available."
        )

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        try:
            result = sm.Logit(response, design).fit(
                disp=False, maxiter=100, tol=1e-12, method="newton"
            )
        except PerfectSeparationError:
            return _unavailable(SEPARATION_NOTE)
        except (np.linalg.LinAlgError, ValueError):
            return _unavailable(COMPUTE_NOTE)

    converged = bool(result.mle_retvals.get("converged", False))
    fitted = np.asarray(result.predict(design), dtype=float)
    if (
        not converged
        or np.any(~np.isfinite(fitted))
        or np.any(fitted <= PROBABILITY_LIMIT)
        or np.any(fitted >= 1.0 - PROBABILITY_LIMIT)
    ):
        return _unavailable(SEPARATION_NOTE)

    estimates = np.asarray(result.params, dtype=float)
    standard_errors = np.asarray(result.bse, dtype=float)
    if (
        np.any(~np.isfinite(estimates))
        or np.any(~np.isfinite(standard_errors))
        or np.any(standard_errors <= 0.0)
    ):
        return _unavailable(COMPUTE_NOTE)

    log_likelihood = float(result.llf)
    null_log_likelihood = float(result.llnull)
    if not (math.isfinite(log_likelihood) and math.isfinite(null_log_likelihood)):
        return _unavailable(COMPUTE_NOTE)
    if null_log_likelihood >= 0.0:
        return _unavailable(COMPUTE_NOTE)

    return LogisticFit(
        available=True,
        estimates=tuple(float(value) for value in estimates),
        standard_errors=tuple(float(value) for value in standard_errors),
        log_likelihood=log_likelihood,
        null_log_likelihood=null_log_likelihood,
    )


__all__ = [
    "COMPUTE_NOTE",
    "SEPARATION_NOTE",
    "LogisticFit",
    "fit_logistic",
]
