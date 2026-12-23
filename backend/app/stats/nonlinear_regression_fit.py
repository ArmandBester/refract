"""Least-squares fit and parameter uncertainty for nonlinear regression."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy import stats
from scipy.optimize import least_squares

from app.stats.nonlinear_regression_equations import (
    EQUATIONS,
    NonlinearEquation,
    default_initial_values,
    evaluate_equation,
)

CURVE_GRID_POINTS = 100


@dataclass(frozen=True)
class FittedNonlinearParameter:
    name: str
    estimate: float
    standard_error: float | None
    t: float | None
    p_value: float | None
    ci_lower: float | None
    ci_upper: float | None


@dataclass(frozen=True)
class NonlinearFit:
    available: bool
    equation: NonlinearEquation
    equation_label: str
    formula: str
    n: int
    parameter_count: int
    residual_degrees_of_freedom: int | None = None
    initial_values: dict[str, float] | None = None
    parameters: tuple[FittedNonlinearParameter, ...] = ()
    r_squared: float | None = None
    adjusted_r_squared: float | None = None
    residual_standard_error: float | None = None
    residuals: tuple[float, ...] = ()
    curve: tuple[tuple[float, float], ...] = ()
    note: str | None = None


class _NonFiniteModel(Exception):
    """Raised internally when a trial parameter set gives a non-finite curve."""


def _unavailable(
    equation: NonlinearEquation,
    n: int,
    parameter_count: int,
    note: str,
    initial_values: dict[str, float],
) -> NonlinearFit:
    definition = EQUATIONS[equation]
    return NonlinearFit(
        available=False,
        equation=equation,
        equation_label=definition.label,
        formula=definition.formula,
        n=n,
        parameter_count=parameter_count,
        initial_values=initial_values,
        note=note,
    )


def fit_nonlinear(
    xs: np.ndarray,
    ys: np.ndarray,
    equation: NonlinearEquation,
    confidence_level: float,
    initial_values: dict[str, float] | None = None,
) -> NonlinearFit:
    """Fit one equation by nonlinear least squares, with plain-language failures."""
    definition = EQUATIONS[equation]
    parameter_names = definition.parameters
    parameter_count = len(parameter_names)
    n = int(xs.size)
    resolved_start = dict(initial_values) if initial_values is not None else {}
    if n == 0:
        return _unavailable(equation, n, parameter_count, "No numeric X-Y pairs.", resolved_start)
    if n < parameter_count + 1:
        return _unavailable(
            equation,
            n,
            parameter_count,
            f"At least {parameter_count + 1} paired observations are required for the "
            f"{definition.label} equation ({parameter_count} parameters).",
            resolved_start,
        )
    if float(xs.min()) == float(xs.max()):
        return _unavailable(
            equation,
            n,
            parameter_count,
            "X has zero variance; curve fitting is undefined.",
            resolved_start,
        )
    if initial_values is None:
        resolved_start = default_initial_values(equation, xs, ys)
    elif set(resolved_start) != set(parameter_names):
        return _unavailable(
            equation,
            n,
            parameter_count,
            "Initial values must name every parameter: " + ", ".join(parameter_names) + ".",
            resolved_start,
        )
    theta0 = np.asarray([resolved_start[name] for name in parameter_names], dtype=float)
    if not bool(np.all(np.isfinite(theta0))):
        return _unavailable(
            equation,
            n,
            parameter_count,
            "Initial values must be finite numbers.",
            resolved_start,
        )

    def residual(theta: np.ndarray) -> np.ndarray:
        values = {name: float(value) for name, value in zip(parameter_names, theta, strict=True)}
        predicted = evaluate_equation(equation, xs, values)
        if not bool(np.all(np.isfinite(predicted))):
            raise _NonFiniteModel
        return np.asarray(predicted - ys, dtype=float)

    try:
        result = least_squares(
            residual,
            theta0,
            method="trf",
            ftol=1e-12,
            xtol=1e-12,
            gtol=1e-12,
            max_nfev=5000,
        )
    except _NonFiniteModel:
        return _unavailable(
            equation,
            n,
            parameter_count,
            "The curve could not be evaluated with these data and starting values.",
            resolved_start,
        )
    except (ValueError, FloatingPointError, np.linalg.LinAlgError):
        return _unavailable(
            equation,
            n,
            parameter_count,
            "The fit could not be computed with these data.",
            resolved_start,
        )
    if not bool(result.success):
        return _unavailable(
            equation,
            n,
            parameter_count,
            "The fit did not converge. Check that the equation matches the data, "
            "or try other starting values.",
            resolved_start,
        )

    theta = np.asarray(result.x, dtype=float)
    values = {name: float(value) for name, value in zip(parameter_names, theta, strict=True)}
    if not all(math.isfinite(value) for value in values.values()):
        return _unavailable(
            equation,
            n,
            parameter_count,
            "The fit did not produce finite parameter values.",
            resolved_start,
        )
    predicted = evaluate_equation(equation, xs, values)
    residuals_array = ys - predicted
    if not bool(np.all(np.isfinite(residuals_array))):
        return _unavailable(
            equation,
            n,
            parameter_count,
            "The fit did not produce finite residuals.",
            resolved_start,
        )

    rss = float(np.sum(residuals_array**2))
    df = n - parameter_count
    sigma2 = rss / df
    residual_se = math.sqrt(sigma2)
    tss = float(np.sum((ys - float(ys.mean())) ** 2))
    r_squared = 1.0 - rss / tss if tss > 0.0 else None
    adjusted_r_squared = 1.0 - (1.0 - r_squared) * (n - 1) / df if r_squared is not None else None
    note: str | None = None

    jacobian = np.asarray(result.jac, dtype=float)
    standard_errors: list[float] | None = None
    try:
        covariance = np.linalg.inv(jacobian.T @ jacobian) * sigma2
        diagonal = np.diag(covariance)
        if bool(np.all(diagonal >= 0.0)):
            candidate = np.sqrt(diagonal)
            if bool(np.all(np.isfinite(candidate))):
                standard_errors = [float(value) for value in candidate]
    except np.linalg.LinAlgError:
        standard_errors = None
    if standard_errors is None:
        note = (
            "Parameter standard errors could not be computed because the fit is poorly determined."
        )

    t_critical = float(stats.t.ppf((1.0 + confidence_level) / 2.0, df))
    fitted_parameters: list[FittedNonlinearParameter] = []
    for index, name in enumerate(parameter_names):
        estimate = values[name]
        standard_error = standard_errors[index] if standard_errors is not None else None
        if standard_error is None:
            fitted_parameters.append(
                FittedNonlinearParameter(
                    name=name,
                    estimate=estimate,
                    standard_error=None,
                    t=None,
                    p_value=None,
                    ci_lower=None,
                    ci_upper=None,
                )
            )
            continue
        if standard_error > 0.0:
            t_value = estimate / standard_error
            p_value = float(2.0 * stats.t.sf(abs(t_value), df))
            ci_lower = estimate - t_critical * standard_error
            ci_upper = estimate + t_critical * standard_error
        else:
            t_value = None
            p_value = None
            ci_lower = estimate
            ci_upper = estimate
        fitted_parameters.append(
            FittedNonlinearParameter(
                name=name,
                estimate=estimate,
                standard_error=standard_error,
                t=t_value,
                p_value=p_value,
                ci_lower=ci_lower,
                ci_upper=ci_upper,
            )
        )

    curve: list[tuple[float, float]] = []
    grid = np.linspace(float(xs.min()), float(xs.max()), CURVE_GRID_POINTS)
    curve_predicted = evaluate_equation(equation, grid, values)
    if bool(np.all(np.isfinite(curve_predicted))):
        curve = [
            (float(grid_x), float(grid_y))
            for grid_x, grid_y in zip(grid, curve_predicted, strict=True)
        ]
    else:
        note = note or ("The fitted curve is not finite over part of the observed X range.")

    numeric_values: list[float | None] = [
        r_squared,
        adjusted_r_squared,
        residual_se,
        *[float(value) for value in residuals_array],
    ]
    all_finite = all(value is None or math.isfinite(value) for value in numeric_values) and all(
        math.isfinite(point) for pair in curve for point in pair
    )
    if not all_finite:
        return _unavailable(
            equation,
            n,
            parameter_count,
            "The fit did not produce finite results.",
            resolved_start,
        )

    return NonlinearFit(
        available=True,
        equation=equation,
        equation_label=definition.label,
        formula=definition.formula,
        n=n,
        parameter_count=parameter_count,
        residual_degrees_of_freedom=df,
        initial_values=resolved_start,
        parameters=tuple(fitted_parameters),
        r_squared=r_squared,
        adjusted_r_squared=adjusted_r_squared,
        residual_standard_error=residual_se,
        residuals=tuple(float(value) for value in residuals_array),
        curve=tuple(curve),
        note=note,
    )


__all__ = [
    "CURVE_GRID_POINTS",
    "FittedNonlinearParameter",
    "NonlinearFit",
    "fit_nonlinear",
]
