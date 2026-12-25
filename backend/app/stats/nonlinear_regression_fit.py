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
from app.stats.nonlinear_regression_interpolation import (
    InterpolationPoint,
    interpolate_curve,
)
from app.stats.nonlinear_regression_models import CiMethod, NonlinearParameterBounds
from app.stats.nonlinear_regression_profile import profile_intervals
from app.stats.nonlinear_regression_uncertainty import (
    BandPoint,
    ResidualPoint,
    confidence_band_points,
    curve_function,
)
from app.stats.nonlinear_regression_uncertainty import residual_points as build_residual_points
from app.stats.nonlinear_regression_weights import (
    WeightChoice,
    apply_weights,
    domain_out_note,
    weighted_fit_stats,
    weighted_out_note,
)

CURVE_GRID_POINTS = 100
BOUND_TOLERANCE = 1e-6


@dataclass(frozen=True)
class FittedNonlinearParameter:
    name: str
    estimate: float
    standard_error: float | None = None
    t: float | None = None
    p_value: float | None = None
    ci_lower: float | None = None
    ci_upper: float | None = None
    fixed: bool = False


@dataclass(frozen=True)
class NonlinearFit:
    available: bool
    equation: NonlinearEquation
    equation_label: str
    formula: str
    n: int
    parameter_count: int
    fitted_parameter_count: int
    residual_degrees_of_freedom: int | None = None
    initial_values: dict[str, float] | None = None
    parameters: tuple[FittedNonlinearParameter, ...] = ()
    r_squared: float | None = None
    adjusted_r_squared: float | None = None
    residual_standard_error: float | None = None
    residuals: tuple[float, ...] = ()
    curve: tuple[tuple[float, float], ...] = ()
    confidence_band: tuple[BandPoint, ...] = ()
    prediction_band: tuple[BandPoint, ...] = ()
    residual_points: tuple[ResidualPoint, ...] = ()
    interpolations: tuple[InterpolationPoint, ...] = ()
    weighted_out_pairs: int = 0
    domain_out_pairs: int = 0
    note: str | None = None


class _NonFiniteModel(Exception):
    """Raised internally when a trial parameter set gives a non-finite curve."""


def _unavailable(
    equation: NonlinearEquation,
    n: int,
    parameter_count: int,
    fitted_parameter_count: int,
    note: str,
    initial_values: dict[str, float],
    weighted_out_pairs: int = 0,
    domain_out_pairs: int = 0,
) -> NonlinearFit:
    definition = EQUATIONS[equation]
    if weighted_out_pairs > 0:
        note = f"{note} {weighted_out_note(weighted_out_pairs)}"
    if domain_out_pairs > 0:
        note = f"{note} {domain_out_note(domain_out_pairs, equation)}"
    return NonlinearFit(
        available=False,
        equation=equation,
        equation_label=definition.label,
        formula=definition.formula,
        n=n,
        parameter_count=parameter_count,
        fitted_parameter_count=fitted_parameter_count,
        initial_values=initial_values,
        weighted_out_pairs=weighted_out_pairs,
        domain_out_pairs=domain_out_pairs,
        note=note,
    )


def near_bound(value: float, bound: float) -> bool:
    return math.isfinite(bound) and abs(value - bound) <= BOUND_TOLERANCE * max(1.0, abs(bound))


def fit_nonlinear(
    xs: np.ndarray,
    ys: np.ndarray,
    equation: NonlinearEquation,
    confidence_level: float,
    initial_values: dict[str, float] | None = None,
    fixed_values: dict[str, float] | None = None,
    bounds: dict[str, NonlinearParameterBounds] | None = None,
    interpolation_y: list[float] | None = None,
    weight_by: WeightChoice = "none",
    ci_method: CiMethod = "wald",
) -> NonlinearFit:
    """Fit one equation by nonlinear least squares, with plain-language failures."""
    weighted = apply_weights(weight_by, xs, ys, equation)
    xs = weighted.xs
    ys = weighted.ys
    weights = weighted.weights
    sqrt_weights = np.sqrt(weights)
    weighted_out = weighted.weighted_out_pairs
    domain_out = weighted.domain_out_pairs
    definition = EQUATIONS[equation]
    parameter_names = definition.parameters
    parameter_count = len(parameter_names)
    fixed = dict(fixed_values) if fixed_values is not None else {}
    bound_map = dict(bounds) if bounds is not None else {}
    free_names = [name for name in parameter_names if name not in fixed]
    fitted_count = len(free_names)
    n = int(xs.size)
    resolved_start: dict[str, float] = dict(initial_values) if initial_values is not None else {}
    if n < fitted_count + 1:
        return _unavailable(
            equation,
            n,
            parameter_count,
            fitted_count,
            f"At least {fitted_count + 1} paired observations are required for the "
            f"{definition.label} equation ({fitted_count} fitted parameters).",
            {**fixed, **resolved_start},
            weighted_out_pairs=weighted_out,
            domain_out_pairs=domain_out,
        )
    if float(xs.min()) == float(xs.max()):
        return _unavailable(
            equation,
            n,
            parameter_count,
            fitted_count,
            "X has zero variance; curve fitting is undefined.",
            {**fixed, **resolved_start},
            weighted_out_pairs=weighted_out,
            domain_out_pairs=domain_out,
        )
    if initial_values is None:
        automatic = default_initial_values(equation, xs, ys, fixed)
        resolved_start = {name: automatic[name] for name in free_names}

    lower_bounds = np.asarray(
        [
            bound_map[name].lower
            if name in bound_map and bound_map[name].lower is not None
            else -np.inf
            for name in free_names
        ],
        dtype=float,
    )
    upper_bounds = np.asarray(
        [
            bound_map[name].upper
            if name in bound_map and bound_map[name].upper is not None
            else np.inf
            for name in free_names
        ],
        dtype=float,
    )
    outside = [
        name
        for index, name in enumerate(free_names)
        if not (lower_bounds[index] <= resolved_start[name] <= upper_bounds[index])
    ]
    if outside:
        prefix = (
            "Automatic starting values lie outside the parameter bounds"
            if initial_values is None
            else "Starting values lie outside the parameter bounds"
        )
        return _unavailable(
            equation,
            n,
            parameter_count,
            fitted_count,
            f"{prefix} for: {', '.join(outside)}. Provide starting values within the bounds.",
            {**fixed, **resolved_start},
            weighted_out_pairs=weighted_out,
            domain_out_pairs=domain_out,
        )

    start_echo = {
        name: fixed[name] if name in fixed else resolved_start[name] for name in parameter_names
    }
    theta0 = np.asarray([resolved_start[name] for name in free_names], dtype=float)

    def residual(theta: np.ndarray) -> np.ndarray:
        free_values = {name: float(value) for name, value in zip(free_names, theta, strict=True)}
        values = {
            name: fixed[name] if name in fixed else free_values[name] for name in parameter_names
        }
        predicted = evaluate_equation(equation, xs, values)
        if not bool(np.all(np.isfinite(predicted))):
            raise _NonFiniteModel
        return np.asarray(sqrt_weights * (predicted - ys), dtype=float)

    result = None
    note: str | None = None
    if fitted_count > 0:
        try:
            result = least_squares(
                residual,
                theta0,
                bounds=(lower_bounds, upper_bounds),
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
                fitted_count,
                "The curve could not be evaluated with these data and starting values.",
                start_echo,
                weighted_out_pairs=weighted_out,
                domain_out_pairs=domain_out,
            )
        except (ValueError, FloatingPointError, np.linalg.LinAlgError):
            return _unavailable(
                equation,
                n,
                parameter_count,
                fitted_count,
                "The fit could not be computed with these data.",
                start_echo,
                weighted_out_pairs=weighted_out,
                domain_out_pairs=domain_out,
            )
        if not bool(result.success):
            return _unavailable(
                equation,
                n,
                parameter_count,
                fitted_count,
                "The fit did not converge. Check that the equation matches the data, "
                "or try other starting values.",
                start_echo,
                weighted_out_pairs=weighted_out,
                domain_out_pairs=domain_out,
            )
        free_values = {name: float(value) for name, value in zip(free_names, result.x, strict=True)}
    else:
        free_values = {}
        note = "All parameters are fixed; no fitting was performed."

    values = {name: fixed[name] if name in fixed else free_values[name] for name in parameter_names}
    if not all(math.isfinite(value) for value in values.values()):
        return _unavailable(
            equation,
            n,
            parameter_count,
            fitted_count,
            "The fit did not produce finite parameter values.",
            start_echo,
            weighted_out_pairs=weighted_out,
            domain_out_pairs=domain_out,
        )
    predicted = evaluate_equation(equation, xs, values)
    residuals_array = ys - predicted
    weighted_residuals = sqrt_weights * residuals_array

    rss, r_squared = weighted_fit_stats(ys, residuals_array, weights)
    df = n - fitted_count
    sigma2 = rss / df
    residual_se = math.sqrt(sigma2)
    adjusted_r_squared = 1.0 - (1.0 - r_squared) * (n - 1) / df if r_squared is not None else None

    standard_errors: list[float] | None = None
    covariance_matrix: np.ndarray | None = None
    if fitted_count > 0:
        assert result is not None
        jacobian = np.asarray(result.jac, dtype=float)
        try:
            candidate_covariance = np.linalg.inv(jacobian.T @ jacobian) * sigma2
            diagonal = np.diag(candidate_covariance)
            if bool(np.all(diagonal >= 0.0)):
                candidate = np.sqrt(diagonal)
                if bool(np.all(np.isfinite(candidate))):
                    standard_errors = [float(value) for value in candidate]
                    covariance_matrix = candidate_covariance
        except np.linalg.LinAlgError:
            standard_errors = None
        if standard_errors is None:
            note = (
                "Parameter standard errors could not be computed because the fit is "
                "poorly determined."
            )

    bound_notes: list[str] = []
    for index, name in enumerate(free_names):
        estimate = values[name]
        if near_bound(estimate, lower_bounds[index]):
            bound_notes.append(
                f"Estimate for {name} is at its lower bound; its standard error and "
                "confidence interval do not account for the bound."
            )
        elif near_bound(estimate, upper_bounds[index]):
            bound_notes.append(
                f"Estimate for {name} is at its upper bound; its standard error and "
                "confidence interval do not account for the bound."
            )
    if bound_notes:
        bound_note = " ".join(bound_notes)
        note = f"{note} {bound_note}" if note else bound_note
    if weighted_out > 0:
        weight_note = weighted_out_note(weighted_out)
        note = f"{note} {weight_note}" if note else weight_note
    if domain_out > 0:
        domain_note = domain_out_note(domain_out, equation)
        note = f"{note} {domain_note}" if note else domain_note

    t_critical = (
        float(stats.t.ppf((1.0 + confidence_level) / 2.0, df))
        if standard_errors is not None and fitted_count > 0
        else 0.0
    )
    profile_cis: dict[str, tuple[float | None, float | None]] = {}
    if (
        ci_method == "profile"
        and fitted_count > 0
        and standard_errors is not None
        and covariance_matrix is not None
    ):

        def profile_residual(trial: np.ndarray) -> np.ndarray | None:
            try:
                return residual(trial)
            except _NonFiniteModel:
                return None

        theta_free = np.asarray([values[name] for name in free_names], dtype=float)
        intervals = profile_intervals(
            profile_residual,
            theta_free,
            lower_bounds,
            upper_bounds,
            standard_errors,
            residual_se,
            t_critical,
        )
        failed_names: list[str] = []
        for name, interval in zip(free_names, intervals, strict=True):
            profile_cis[name] = interval
            if interval == (None, None):
                failed_names.append(name)
        if failed_names:
            profile_note = (
                "Profile confidence intervals are not available for: "
                + ", ".join(failed_names)
                + "."
            )
            note = f"{note} {profile_note}" if note else profile_note
    free_index = {name: index for index, name in enumerate(free_names)}
    fitted_parameters: list[FittedNonlinearParameter] = []
    for name in parameter_names:
        estimate = values[name]
        if name in fixed:
            fitted_parameters.append(
                FittedNonlinearParameter(name=name, estimate=estimate, fixed=True)
            )
            continue
        standard_error = standard_errors[free_index[name]] if standard_errors is not None else None
        if standard_error is None:
            fitted_parameters.append(FittedNonlinearParameter(name=name, estimate=estimate))
        elif standard_error > 0.0:
            t_value = estimate / standard_error
            ci_lower: float | None = estimate - t_critical * standard_error
            ci_upper: float | None = estimate + t_critical * standard_error
            if name in profile_cis:
                ci_lower, ci_upper = profile_cis[name]
            fitted_parameters.append(
                FittedNonlinearParameter(
                    name=name,
                    estimate=estimate,
                    standard_error=standard_error,
                    t=t_value,
                    p_value=float(2.0 * stats.t.sf(abs(t_value), df)),
                    ci_lower=ci_lower,
                    ci_upper=ci_upper,
                )
            )
        else:
            fitted_parameters.append(
                FittedNonlinearParameter(
                    name=name,
                    estimate=estimate,
                    standard_error=standard_error,
                    ci_lower=estimate,
                    ci_upper=estimate,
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
        curve_note = "The fitted curve is not finite over part of the observed X range."
        note = f"{note} {curve_note}" if note else curve_note

    confidence_band = tuple(
        confidence_band_points(
            equation,
            grid,
            curve_predicted,
            values,
            free_names,
            covariance_matrix,
            t_critical,
        )
    )
    if not confidence_band:
        band_note = "Confidence bands are not available."
        note = f"{note} {band_note}" if note else band_note
    prediction_band: tuple[BandPoint, ...] = ()
    if weight_by != "none":
        prediction_note = "Prediction bands are not available for weighted fits."
        note = f"{note} {prediction_note}" if note else prediction_note
    else:
        prediction_band = tuple(
            confidence_band_points(
                equation,
                grid,
                curve_predicted,
                values,
                free_names,
                covariance_matrix,
                t_critical,
                residual_se**2,
            )
        )
        if not prediction_band:
            prediction_note = "Prediction bands are not available."
            note = f"{note} {prediction_note}" if note else prediction_note
    residual_point_list = tuple(
        build_residual_points(
            xs,
            ys,
            residuals_array,
            residual_se,
            diagnostic_residuals=weighted_residuals,
        )
    )
    interpolation_points: tuple[InterpolationPoint, ...] = ()
    if interpolation_y:
        theta_free = np.asarray([values[name] for name in free_names], dtype=float)
        interpolation_points = tuple(
            interpolate_curve(
                curve_function(equation, values, free_names),
                float(xs.min()),
                float(xs.max()),
                theta_free,
                covariance_matrix,
                t_critical,
                interpolation_y,
            )
        )

    numeric_values: list[float | None] = [
        r_squared,
        adjusted_r_squared,
        residual_se,
        *[float(value) for value in residuals_array],
        *[float(value) for value in weighted_residuals],
    ]
    all_finite = all(value is None or math.isfinite(value) for value in numeric_values) and all(
        math.isfinite(point) for pair in curve for point in pair
    )
    if not all_finite:
        return _unavailable(
            equation,
            n,
            parameter_count,
            fitted_count,
            "The fit did not produce finite results.",
            start_echo,
            weighted_out_pairs=weighted_out,
            domain_out_pairs=domain_out,
        )

    return NonlinearFit(
        available=True,
        equation=equation,
        equation_label=definition.label,
        formula=definition.formula,
        n=n,
        parameter_count=parameter_count,
        fitted_parameter_count=fitted_count,
        residual_degrees_of_freedom=df,
        initial_values=start_echo,
        parameters=tuple(fitted_parameters),
        r_squared=r_squared,
        adjusted_r_squared=adjusted_r_squared,
        residual_standard_error=residual_se,
        residuals=tuple(float(value) for value in weighted_residuals),
        curve=tuple(curve),
        confidence_band=confidence_band,
        prediction_band=prediction_band,
        residual_points=residual_point_list,
        interpolations=interpolation_points,
        weighted_out_pairs=weighted_out,
        domain_out_pairs=domain_out,
        note=note,
    )


__all__ = [
    "CURVE_GRID_POINTS",
    "FittedNonlinearParameter",
    "NonlinearFit",
    "fit_nonlinear",
    "near_bound",
]
