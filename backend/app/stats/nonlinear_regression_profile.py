"""Profile-likelihood confidence intervals for nonlinear regression."""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence

import numpy as np
from scipy.optimize import brentq, least_squares

PROFILE_MAX_SPAN = 50.0
PROFILE_STEP_FACTOR = 2.0
PROFILE_ROOT_TOLERANCE = 1e-10

ResidualFunction = Callable[[np.ndarray], np.ndarray | None]


class _ProfileFailure(Exception):
    """Raised internally when a trial parameter set gives a non-finite residual."""


def _rss(residual: ResidualFunction, theta: np.ndarray) -> float | None:
    try:
        values = residual(theta)
    except (ValueError, FloatingPointError, np.linalg.LinAlgError):
        return None
    if values is None:
        return None
    array = np.asarray(values, dtype=float)
    if not bool(np.all(np.isfinite(array))):
        return None
    return float(array @ array)


def _rss_with_fixed(
    residual: ResidualFunction,
    theta_hat: np.ndarray,
    lower: np.ndarray,
    upper: np.ndarray,
    index: int,
    value: float,
) -> float | None:
    trial = theta_hat.copy()
    trial[index] = value
    vary = [i for i in range(theta_hat.size) if i != index]
    if not vary:
        return _rss(residual, trial)
    start = np.clip(theta_hat[vary], lower[vary], upper[vary])

    def reduced(z: np.ndarray) -> np.ndarray:
        theta = trial.copy()
        theta[vary] = z
        values = residual(theta)
        if values is None:
            raise _ProfileFailure
        array = np.asarray(values, dtype=float)
        if not bool(np.all(np.isfinite(array))):
            raise _ProfileFailure
        return array

    try:
        result = least_squares(
            reduced,
            start,
            bounds=(lower[vary], upper[vary]),
            method="trf",
            ftol=1e-12,
            xtol=1e-12,
            gtol=1e-12,
            max_nfev=5000,
        )
    except (_ProfileFailure, ValueError, FloatingPointError, np.linalg.LinAlgError):
        return None
    if not bool(result.success):
        return None
    return 2.0 * float(result.cost)


def _endpoint(
    residual: ResidualFunction,
    theta_hat: np.ndarray,
    lower: np.ndarray,
    upper: np.ndarray,
    index: int,
    estimate: float,
    standard_error: float,
    rss_min: float,
    sigma2: float,
    t_critical: float,
    direction: int,
) -> float | None:
    bound = upper[index] if direction > 0 else lower[index]
    offset = t_critical * standard_error
    if not math.isfinite(offset) or offset <= 0.0:
        return None

    def g(value: float) -> float:
        rss = _rss_with_fixed(residual, theta_hat, lower, upper, index, value)
        if rss is None:
            raise _ProfileFailure
        increase = max(rss - rss_min, 0.0)
        return math.sqrt(increase / sigma2) - t_critical

    previous = estimate
    while offset <= PROFILE_MAX_SPAN * standard_error:
        raw = estimate + direction * offset
        candidate = min(raw, bound) if direction > 0 else max(raw, bound)
        hit_bound = candidate != raw
        if candidate == previous:
            return None
        rss = _rss_with_fixed(residual, theta_hat, lower, upper, index, candidate)
        if rss is None:
            return None
        magnitude = math.sqrt(max(rss - rss_min, 0.0) / sigma2)
        if magnitude >= t_critical:
            low_value, high_value = sorted((previous, candidate))
            try:
                root = brentq(
                    g,
                    low_value,
                    high_value,
                    xtol=PROFILE_ROOT_TOLERANCE,
                    rtol=PROFILE_ROOT_TOLERANCE,
                )
            except (_ProfileFailure, ValueError, FloatingPointError, np.linalg.LinAlgError):
                return None
            return float(root)
        if hit_bound:
            return None
        previous = candidate
        offset *= PROFILE_STEP_FACTOR
    return None


def profile_intervals(
    residual: ResidualFunction,
    theta_hat: np.ndarray,
    lower: np.ndarray,
    upper: np.ndarray,
    standard_errors: Sequence[float],
    residual_se: float,
    t_critical: float,
) -> list[tuple[float | None, float | None]]:
    """Return profile-likelihood intervals for every free parameter in theta order."""
    theta = np.asarray(theta_hat, dtype=float)
    rss_min = _rss(residual, theta)
    sigma2 = residual_se * residual_se
    intervals: list[tuple[float | None, float | None]] = []
    for index, raw_estimate in enumerate(theta):
        estimate = float(raw_estimate)
        standard_error = float(standard_errors[index])
        if (
            rss_min is None
            or not math.isfinite(estimate)
            or not math.isfinite(standard_error)
            or t_critical <= 0.0
        ):
            intervals.append((None, None))
            continue
        if standard_error == 0.0 or sigma2 <= 0.0:
            intervals.append((estimate, estimate))
            continue
        lower_ci = _endpoint(
            residual,
            theta,
            lower,
            upper,
            index,
            estimate,
            standard_error,
            rss_min,
            sigma2,
            t_critical,
            -1,
        )
        upper_ci = _endpoint(
            residual,
            theta,
            lower,
            upper,
            index,
            estimate,
            standard_error,
            rss_min,
            sigma2,
            t_critical,
            1,
        )
        if lower_ci is None or upper_ci is None or not (lower_ci <= estimate <= upper_ci):
            intervals.append((None, None))
        else:
            intervals.append((lower_ci, upper_ci))
    return intervals


def failed_profile_note(labels: Sequence[str]) -> str | None:
    """Return the note for parameters without profile intervals, if any."""
    if not labels:
        return None
    return "Profile confidence intervals are not available for: " + ", ".join(labels) + "."


def profile_confidence_intervals(
    residual: ResidualFunction,
    theta_hat: np.ndarray,
    free_names: Sequence[str],
    lower: np.ndarray,
    upper: np.ndarray,
    standard_errors: Sequence[float],
    residual_se: float,
    t_critical: float,
) -> tuple[dict[str, tuple[float | None, float | None]], str | None]:
    """Return profile intervals by parameter name and the failure note, if any."""
    intervals = profile_intervals(
        residual, theta_hat, lower, upper, standard_errors, residual_se, t_critical
    )
    result = {name: interval for name, interval in zip(free_names, intervals, strict=True)}
    failed = [name for name, interval in result.items() if interval == (None, None)]
    return result, failed_profile_note(failed)


__all__ = ["failed_profile_note", "profile_confidence_intervals", "profile_intervals"]
