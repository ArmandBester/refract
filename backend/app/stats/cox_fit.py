"""Numerical Cox fit and proportional-hazards score test."""

from __future__ import annotations

import math
from collections.abc import Iterator
from dataclasses import dataclass

import numpy as np
from scipy import linalg, stats


class CoxFitError(ValueError):
    """Raised when the Cox model or its information matrix is singular."""


@dataclass(frozen=True)
class CoxFitResult:
    beta: np.ndarray
    covariance: np.ndarray
    standard_error: np.ndarray
    log_likelihood: float
    null_log_likelihood: float


def _risk_sets(
    time: np.ndarray,
    event: np.ndarray,
    design: np.ndarray,
    weights: np.ndarray,
) -> Iterator[
    tuple[
        float,
        np.ndarray,
        int,
        float,
        float,
        np.ndarray,
        np.ndarray,
        np.ndarray,
        np.ndarray,
        np.ndarray,
    ]
]:
    """Yield per-event-time risk-set summaries shared by fit and PH test."""
    for current_time in sorted(set(float(value) for value in time[event == 1])):
        at_risk = time >= current_time
        deaths = (time == current_time) & (event == 1)
        deaths_count = int(deaths.sum())
        s0 = float(weights[at_risk].sum())
        s1 = float(weights[deaths].sum())
        sx = (weights[at_risk, None] * design[at_risk]).sum(axis=0)
        sd = (weights[deaths, None] * design[deaths]).sum(axis=0)
        sxx = (
            weights[at_risk, None, None] * design[at_risk, :, None] * design[at_risk, None, :]
        ).sum(axis=0)
        sdd = (weights[deaths, None, None] * design[deaths, :, None] * design[deaths, None, :]).sum(
            axis=0
        )
        death_design = design[deaths].sum(axis=0)
        yield current_time, deaths, deaths_count, s0, s1, sx, sd, sxx, sdd, death_design


def _terms(
    beta: np.ndarray,
    design: np.ndarray,
    time: np.ndarray,
    event: np.ndarray,
    ties: str,
) -> tuple[float, np.ndarray, np.ndarray]:
    n_coefficients = design.shape[1]
    eta = design @ beta
    weights = np.exp(eta)
    log_likelihood = 0.0
    gradient = np.zeros(n_coefficients, dtype=float)
    information = np.zeros((n_coefficients, n_coefficients), dtype=float)
    for _current_time, deaths, deaths_count, s0, s1, sx, sd, sxx, sdd, death_design in _risk_sets(
        time, event, design, weights
    ):
        log_likelihood += float((design[deaths] @ beta).sum())
        gradient += death_design
        if ties == "efron":
            for step in range(deaths_count):
                fraction = step / deaths_count
                denominator = s0 - fraction * s1
                if not math.isfinite(denominator) or denominator <= 0.0:
                    raise CoxFitError("Invalid Cox risk set.")
                numerator = sx - fraction * sd
                numerator2 = sxx - fraction * sdd
                log_likelihood -= math.log(denominator)
                mean = numerator / denominator
                gradient -= mean
                information += numerator2 / denominator - np.outer(mean, mean)
        else:
            mean = sx / s0
            log_likelihood -= deaths_count * math.log(s0)
            gradient -= deaths_count * mean
            information += deaths_count * (sxx / s0 - np.outer(mean, mean))
    return float(log_likelihood), gradient, information


def fit_cox(
    design: np.ndarray,
    time: np.ndarray,
    event: np.ndarray,
    ties: str,
) -> CoxFitResult:
    """Fit a Cox model with Newton-Raphson and return beta and covariance."""
    n_coefficients = design.shape[1]
    if n_coefficients == 0 or time.size == 0 or not np.any(event == 1):
        raise CoxFitError("Cox regression needs predictors and events.")
    beta = np.zeros(n_coefficients, dtype=float)
    try:
        log_likelihood, gradient, information = _terms(beta, design, time, event, ties)
        null_log_likelihood = log_likelihood
        for _ in range(100):
            if not (
                math.isfinite(log_likelihood)
                and np.all(np.isfinite(gradient))
                and np.all(np.isfinite(information))
            ):
                raise CoxFitError("Non-finite Cox terms.")
            try:
                step = linalg.solve(information, gradient)
            except linalg.LinAlgError as exc:
                raise CoxFitError("Singular Cox information matrix.") from exc
            if not np.all(np.isfinite(step)):
                raise CoxFitError("Non-finite Cox step.")
            scale = 1.0
            new_beta = beta + step
            new_ll, new_gradient, new_information = _terms(new_beta, design, time, event, ties)
            while (not math.isfinite(new_ll) or new_ll < log_likelihood - 1e-9) and scale > 1e-8:
                scale *= 0.5
                new_beta = beta + scale * step
                new_ll, new_gradient, new_information = _terms(new_beta, design, time, event, ties)
            if not math.isfinite(new_ll):
                raise CoxFitError("Non-finite Cox log likelihood.")
            beta = new_beta
            log_likelihood = new_ll
            gradient = new_gradient
            information = new_information
            if float(np.max(np.abs(scale * step))) < 1e-10:
                break
        else:
            raise CoxFitError("Cox model did not converge.")
        if not (np.all(np.isfinite(beta)) and np.all(np.isfinite(information))):
            raise CoxFitError("Non-finite Cox fit.")
        covariance = linalg.inv(information)
        if not np.all(np.isfinite(covariance)):
            raise CoxFitError("Non-finite Cox covariance.")
        diagonal = np.diag(covariance)
        if np.any(diagonal <= 0.0):
            raise CoxFitError("Non-positive Cox variance.")
        standard_error = np.sqrt(diagonal)
    except (ValueError, FloatingPointError, linalg.LinAlgError) as exc:
        raise CoxFitError("Cox fit failed.") from exc
    return CoxFitResult(
        beta=beta,
        covariance=covariance,
        standard_error=standard_error,
        log_likelihood=float(log_likelihood),
        null_log_likelihood=float(null_log_likelihood),
    )


def _km_transform(time: np.ndarray, event: np.ndarray) -> dict[float, float]:
    unique_times = sorted(set(float(value) for value in time))
    at_risk = len(time)
    survival = 1.0
    left_survival: dict[float, float] = {}
    for current_time in unique_times:
        left_survival[current_time] = survival
        at_time = time == current_time
        events = int((at_time & (event == 1)).sum())
        censored = int((at_time & (event == 0)).sum())
        if events > 0:
            survival *= 1.0 - events / at_risk
        at_risk -= events + censored
    return {value: 1.0 - left_survival[value] for value in unique_times}


def ph_test(
    design: np.ndarray,
    time: np.ndarray,
    event: np.ndarray,
    beta: np.ndarray,
    ties: str,
    term_slices: list[list[int]],
    term_names: list[str],
) -> tuple[list[tuple[str, float, int, float]], float, int, float]:
    """Compute R cox.zph-compatible score tests using the KM transform."""
    n_coefficients = design.shape[1]
    eta = design @ beta
    weights = np.exp(eta)
    transformed = _km_transform(time, event)
    mean_transformed = float(np.mean([transformed[float(value)] for value in time[event == 1]]))
    gtime = {value: transformed[value] - mean_transformed for value in transformed}

    u2 = np.zeros(n_coefficients, dtype=float)
    i11 = np.zeros((n_coefficients, n_coefficients), dtype=float)
    i12 = np.zeros((n_coefficients, n_coefficients), dtype=float)
    i22 = np.zeros((n_coefficients, n_coefficients), dtype=float)
    for current_time, _deaths, deaths_count, s0, s1, sx, sd, sxx, sdd, death_design in _risk_sets(
        time, event, design, weights
    ):
        score = death_design.copy()
        covariance = np.zeros((n_coefficients, n_coefficients), dtype=float)
        if ties == "efron":
            for step in range(deaths_count):
                fraction = step / deaths_count
                denominator = s0 - fraction * s1
                numerator = sx - fraction * sd
                numerator2 = sxx - fraction * sdd
                mean = numerator / denominator
                score -= mean
                covariance += numerator2 / denominator - np.outer(mean, mean)
        else:
            mean = sx / s0
            score -= deaths_count * mean
            covariance += deaths_count * (sxx / s0 - np.outer(mean, mean))
        g = gtime[current_time]
        u2 += g * score
        i11 += covariance
        i12 += g * covariance
        i22 += g * g * covariance

    augmented = np.block([[i11, i12], [i12.T, i22]])
    try:
        terms = []
        for name, indices in zip(term_names, term_slices, strict=True):
            selected = list(range(n_coefficients)) + [n_coefficients + index for index in indices]
            matrix = augmented[np.ix_(selected, selected)]
            vector = np.zeros(n_coefficients + len(indices), dtype=float)
            vector[n_coefficients:] = u2[indices]
            statistic = float(vector @ linalg.solve(matrix, vector))
            if not math.isfinite(statistic) or statistic < -1e-9:
                raise CoxFitError("Invalid PH term statistic.")
            statistic = max(statistic, 0.0)
            degrees = len(indices)
            terms.append((name, statistic, degrees, float(stats.chi2.sf(statistic, degrees))))
        full_vector = np.concatenate([np.zeros(n_coefficients), u2])
        global_statistic = float(full_vector @ linalg.solve(augmented, full_vector))
        if not math.isfinite(global_statistic) or global_statistic < -1e-9:
            raise CoxFitError("Invalid PH global statistic.")
        global_statistic = max(global_statistic, 0.0)
        global_df = n_coefficients
        global_p = float(stats.chi2.sf(global_statistic, global_df))
        if not math.isfinite(global_p):
            raise CoxFitError("Invalid PH p-value.")
    except (ValueError, linalg.LinAlgError, FloatingPointError) as exc:
        raise CoxFitError("PH test failed.") from exc
    return terms, global_statistic, global_df, global_p
