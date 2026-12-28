"""Ordinary least-squares fit for multiple linear regression."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy import stats

from app.stats.column_data import power_of_two_scale

STANDARDIZED_RESIDUAL_THRESHOLD = 2.0
VIF_THRESHOLD = 5.0


@dataclass(frozen=True)
class FittedCoefficient:
    estimate: float
    standard_error: float
    t: float | None
    p_value: float | None
    ci_lower: float
    ci_upper: float


@dataclass(frozen=True)
class MultipleLinearFit:
    available: bool
    n: int
    predictor_count: int
    residual_degrees_of_freedom: int | None = None
    r_squared: float | None = None
    adjusted_r_squared: float | None = None
    residual_standard_error: float | None = None
    f_statistic: float | None = None
    f_p_value: float | None = None
    coefficients: tuple[FittedCoefficient, ...] = ()
    fitted: tuple[float, ...] = ()
    leverage: tuple[float, ...] = ()
    residuals: tuple[float, ...] = ()
    standardized_residuals: tuple[float | None, ...] = ()
    cooks_distance_threshold: float | None = None
    cooks_distances: tuple[float | None, ...] = ()
    variance_inflation_factors: tuple[float, ...] = ()
    note: str | None = None


def _unavailable(note: str, n: int, predictor_count: int) -> MultipleLinearFit:
    return MultipleLinearFit(
        available=False,
        n=n,
        predictor_count=predictor_count,
        note=note,
    )


def _all_finite(fit: MultipleLinearFit) -> bool:
    values: list[float | None] = [
        fit.r_squared,
        fit.adjusted_r_squared,
        fit.residual_standard_error,
        fit.f_statistic,
        fit.f_p_value,
        *fit.fitted,
        *fit.leverage,
        *fit.residuals,
        *fit.standardized_residuals,
        fit.cooks_distance_threshold,
        *fit.cooks_distances,
        *fit.variance_inflation_factors,
    ]
    for coefficient in fit.coefficients:
        values.extend(
            [
                coefficient.estimate,
                coefficient.standard_error,
                coefficient.t,
                coefficient.p_value,
                coefficient.ci_lower,
                coefficient.ci_upper,
            ]
        )
    return all(value is None or math.isfinite(value) for value in values)


def fit_multiple_linear(
    predictors: np.ndarray,
    response: np.ndarray,
    confidence_level: float,
) -> MultipleLinearFit:
    """Fit y = intercept + sum(b_j * x_j) by ordinary least squares."""
    n, k = predictors.shape
    df = n - k - 1
    if k < 1:
        return _unavailable("At least one predictor is required.", n, k)
    if n < k + 2:
        return _unavailable(
            f"At least {k + 2} complete rows are required for {k} predictors "
            "(residual degrees of freedom must be positive).",
            n,
            k,
        )

    # Sort rows into a canonical order so results do not depend on row order.
    # Per-row outputs are restored to the input order before returning.
    row_order = np.lexsort((*predictors.T, response))
    row_inverse = np.argsort(row_order).tolist()
    predictors = predictors[row_order]
    response = response[row_order]

    x_means = predictors.mean(axis=0)
    y_mean = float(response.mean())
    centered = predictors - x_means
    x_scales = np.max(np.abs(centered), axis=0)
    if bool(np.any(x_scales == 0.0)):
        return _unavailable("A predictor has zero variance; regression is undefined.", n, k)
    y_centered = response - y_mean
    y_scale = power_of_two_scale(float(np.max(np.abs(y_centered))))
    xs = centered / x_scales
    ys = y_centered / y_scale

    try:
        u, singular_values, vt = np.linalg.svd(xs, full_matrices=False)
    except np.linalg.LinAlgError:
        return _unavailable("Regression is not computable for these data.", n, k)
    if not (
        np.all(np.isfinite(u))
        and np.all(np.isfinite(singular_values))
        and np.all(np.isfinite(vt))
    ):
        return _unavailable("Regression is not computable for these data.", n, k)
    tolerance = (
        max(n, k) * np.finfo(float).eps * float(singular_values[0]) if singular_values.size else 0.0
    )
    if singular_values.size < k or float(singular_values[-1]) <= tolerance:
        return _unavailable("Predictors are collinear; regression is undefined.", n, k)

    scaled_basis = vt.T / singular_values
    inverse_diagonal = np.sum(scaled_basis * scaled_basis, axis=1)
    variance_inflation_factors = np.sum(xs * xs, axis=0) * inverse_diagonal
    slope_scaled = scaled_basis @ (u.T @ ys)
    residual_scaled = ys - xs @ slope_scaled
    rss_scaled = float(np.dot(residual_scaled, residual_scaled))
    tss_scaled = float(np.dot(ys, ys))
    residual_var_scaled = rss_scaled / df
    residual_root_scaled = math.sqrt(residual_var_scaled)

    slopes = slope_scaled * (y_scale / x_scales)
    intercept = y_mean - float(np.dot(slopes, x_means))
    residuals = residual_scaled * y_scale
    residual_se = residual_root_scaled * y_scale
    fitted = response - residuals
    leverage = 1.0 / n + np.sum(u * u, axis=1)
    coefficient_count = k + 1
    cooks_threshold = float(stats.f.ppf(0.5, coefficient_count, df))
    standardized_residuals: list[float | None] = []
    cooks_distances: list[float | None] = []
    for residual_value, h_value in zip(residuals, leverage, strict=True):
        h = float(h_value)
        if residual_se > 0.0 and h < 1.0:
            standardized = float(residual_value) / (residual_se * math.sqrt(1.0 - h))
            standardized_residuals.append(standardized)
            cooks_distances.append(
                standardized * standardized * h / (coefficient_count * (1.0 - h))
            )
        else:
            standardized_residuals.append(None)
            cooks_distances.append(None)
    t_critical = float(stats.t.ppf((1.0 + confidence_level) / 2.0, df))

    mean_scaled = x_means / x_scales
    projection = scaled_basis.T @ mean_scaled
    intercept_factor = 1.0 / n + float(np.dot(projection, projection))
    intercept_se = residual_root_scaled * y_scale * math.sqrt(intercept_factor)
    raw_coefficients: list[tuple[float, float]] = [(intercept, intercept_se)]
    for index in range(k):
        slope_se = (
            residual_root_scaled
            * y_scale
            * math.sqrt(float(inverse_diagonal[index]))
            / float(x_scales[index])
        )
        raw_coefficients.append((float(slopes[index]), slope_se))

    coefficients: list[FittedCoefficient] = []
    for estimate, standard_error in raw_coefficients:
        t_value = estimate / standard_error if standard_error > 0 else None
        p_value = float(2.0 * stats.t.sf(abs(t_value), df)) if t_value is not None else None
        coefficients.append(
            FittedCoefficient(
                estimate=estimate,
                standard_error=standard_error,
                t=t_value,
                p_value=p_value,
                ci_lower=estimate - t_critical * standard_error,
                ci_upper=estimate + t_critical * standard_error,
            )
        )

    r_squared = max(0.0, 1.0 - rss_scaled / tss_scaled) if tss_scaled > 0 else None
    adjusted_r_squared = 1.0 - (1.0 - r_squared) * (n - 1) / df if r_squared is not None else None
    f_statistic = (
        max(0.0, ((tss_scaled - rss_scaled) / k) / (rss_scaled / df))
        if rss_scaled > 0 and tss_scaled > 0
        else None
    )
    f_p_value = float(stats.f.sf(f_statistic, k, df)) if f_statistic is not None else None

    fitted = fitted[row_inverse]
    leverage = leverage[row_inverse]
    residuals = residuals[row_inverse]
    standardized_residuals = [standardized_residuals[i] for i in row_inverse]
    cooks_distances = [cooks_distances[i] for i in row_inverse]

    fit = MultipleLinearFit(
        available=True,
        n=n,
        predictor_count=k,
        residual_degrees_of_freedom=df,
        r_squared=r_squared,
        adjusted_r_squared=adjusted_r_squared,
        residual_standard_error=residual_se,
        f_statistic=f_statistic,
        f_p_value=f_p_value,
        coefficients=tuple(coefficients),
        fitted=tuple(float(value) for value in fitted),
        leverage=tuple(float(value) for value in leverage),
        residuals=tuple(float(value) for value in residuals),
        standardized_residuals=tuple(standardized_residuals),
        cooks_distance_threshold=cooks_threshold,
        cooks_distances=tuple(cooks_distances),
        variance_inflation_factors=tuple(float(value) for value in variance_inflation_factors),
    )
    if not _all_finite(fit):
        return _unavailable("The model could not be computed within floating-point limits.", n, k)
    return fit


__all__ = [
    "STANDARDIZED_RESIDUAL_THRESHOLD",
    "VIF_THRESHOLD",
    "FittedCoefficient",
    "MultipleLinearFit",
    "fit_multiple_linear",
]
