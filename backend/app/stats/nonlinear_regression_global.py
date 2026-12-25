"""Shared-parameter global nonlinear regression across Y columns."""

from __future__ import annotations

import math
from functools import partial

import numpy as np
from scipy import stats
from scipy.optimize import least_squares

from app.stats.common import ResidualDiagnostics, shapiro_wilk, sign_runs_test
from app.stats.nonlinear_regression_custom import CustomEquation, resolve_equation
from app.stats.nonlinear_regression_equations import (
    NonlinearEquation,
    default_initial_values,
)
from app.stats.nonlinear_regression_fit import CURVE_GRID_POINTS, near_bound
from app.stats.nonlinear_regression_global_helpers import (
    GlobalCurveEvaluator,
    GlobalFitComputation,
    YSeriesData,
    parameter_result,
)
from app.stats.nonlinear_regression_interpolation import interpolate_curve
from app.stats.nonlinear_regression_models import (
    CiMethod,
    NonlinearBandPoint,
    NonlinearCurvePoint,
    NonlinearGlobalFitResult,
    NonlinearGlobalYResult,
    NonlinearInterpolationResult,
    NonlinearParameterBounds,
    NonlinearParameterResult,
    NonlinearResidualPoint,
)
from app.stats.nonlinear_regression_profile import failed_profile_note, profile_intervals
from app.stats.nonlinear_regression_uncertainty import band_points_for_function
from app.stats.nonlinear_regression_uncertainty import residual_points as build_residual_points
from app.stats.nonlinear_regression_weights import (
    WeightChoice,
    apply_weights,
    domain_out_note,
    weighted_fit_stats,
    weighted_out_note,
)


class _NonFiniteModel(Exception):
    """Raised internally when a trial parameter set gives a non-finite curve."""


def fit_global_nonlinear(
    equation: NonlinearEquation,
    confidence_level: float,
    initial_values: dict[str, float] | None,
    fixed_values: dict[str, float] | None,
    bounds: dict[str, NonlinearParameterBounds] | None,
    shared_parameters: list[str],
    x_title: str,
    series: list[YSeriesData],
    interpolation_y: list[float] | None = None,
    weight_by: WeightChoice = "none",
    ci_method: CiMethod = "wald",
    custom_equation: CustomEquation | None = None,
) -> GlobalFitComputation:
    """Fit shared and per-Y parameter groups across multiple Y columns."""
    if equation == "custom" and initial_values is None:
        raise ValueError("Custom equations require initial values for every free parameter.")
    resolved = resolve_equation(equation, custom_equation)
    all_names = resolved.parameters
    fixed = dict(fixed_values or {})
    shared_set = set(shared_parameters)
    shared_names = [name for name in all_names if name in shared_set]
    per_y_names = [name for name in all_names if name not in fixed and name not in shared_set]
    global_param_names = [name for name in all_names if name in fixed or name in shared_set]
    entries: list[tuple[int | None, str]] = [(None, name) for name in shared_names] + [
        (y_index, name) for y_index in range(len(series)) for name in per_y_names
    ]
    fitted_count = len(entries)
    prepared = [(item, apply_weights(weight_by, item.xs, item.ys, equation)) for item in series]
    weighted_counts = [weighted.weighted_out_pairs for _, weighted in prepared]
    domain_counts = [weighted.domain_out_pairs for _, weighted in prepared]
    excluded_total = sum(weighted_counts)
    domain_total = sum(domain_counts)
    total_n = sum(weighted.xs.size for _, weighted in prepared)

    def fail(
        note: str,
        start_echo: dict[str, float] | None = None,
    ) -> GlobalFitComputation:
        if excluded_total > 0:
            note = f"{note} {weighted_out_note(excluded_total)}"
        if domain_total > 0:
            note = f"{note} {domain_out_note(domain_total, equation)}"
        y_results = [
            NonlinearGlobalYResult(
                column_index=item.column_index,
                title=item.title,
                n_pairs=item.n_pairs,
                missing_pairs=item.missing_pairs,
                non_numeric_pairs=item.non_numeric_pairs,
                weighted_out_pairs=weighted_counts[index],
                domain_out_pairs=domain_counts[index],
                x_title=x_title,
                diagnostics=ResidualDiagnostics(),
            )
            for index, item in enumerate(series)
        ]
        fit = NonlinearGlobalFitResult(
            available=False,
            equation=resolved.equation,
            equation_label=resolved.label,
            formula=resolved.formula,
            n=total_n,
            y_count=len(series),
            parameter_count=len(all_names),
            fitted_parameter_count=fitted_count,
            initial_values=start_echo or {},
            note=note,
        )
        return GlobalFitComputation(fit=fit, y_results=y_results)

    empty_titles = [item.title for item in series if item.n_pairs == 0]
    if empty_titles:
        return fail(
            "Every Y column needs at least one valid X-Y pair for a shared fit; "
            f"no pairs for: {', '.join(empty_titles)}."
        )
    weighted_empty = [item.title for item, weighted in prepared if weighted.xs.size == 0]
    if weighted_empty:
        return fail(
            "After weighting, every Y column needs at least one valid X-Y pair "
            f"for a shared fit; no pairs for: {', '.join(weighted_empty)}."
        )
    if total_n < fitted_count + 1:
        return fail(
            f"At least {fitted_count + 1} paired observations across all Y columns "
            f"are required for this shared fit ({fitted_count} fitted parameters)."
        )
    pooled_x = np.concatenate([weighted.xs for _, weighted in prepared])
    if float(pooled_x.min()) == float(pooled_x.max()):
        return fail("X has zero variance; curve fitting is undefined.")

    if initial_values is not None:
        shared_start = {name: initial_values[name] for name in shared_names}
        per_y_start = [{name: initial_values[name] for name in per_y_names} for _ in series]
    else:
        pooled_y = np.concatenate([weighted.ys for _, weighted in prepared])
        automatic_shared = default_initial_values(equation, pooled_x, pooled_y, fixed)
        shared_start = {name: automatic_shared[name] for name in shared_names}
        per_y_start = []
        for _, weighted in prepared:
            automatic = default_initial_values(equation, weighted.xs, weighted.ys, fixed)
            per_y_start.append({name: automatic[name] for name in per_y_names})

    bound_map: dict[str, NonlinearParameterBounds] = dict(bounds or {})
    lower_bounds = np.empty(fitted_count, dtype=float)
    upper_bounds = np.empty(fitted_count, dtype=float)
    theta0 = np.empty(fitted_count, dtype=float)
    for index, (y_index, name) in enumerate(entries):
        bound = bound_map.get(name)
        lower_bounds[index] = (
            bound.lower if bound is not None and bound.lower is not None else -np.inf
        )
        upper_bounds[index] = (
            bound.upper if bound is not None and bound.upper is not None else np.inf
        )
        theta0[index] = shared_start[name] if y_index is None else per_y_start[y_index][name]
    outside_labels = [
        name if y_index is None else f"{series[y_index].title}: {name}"
        for index, (y_index, name) in enumerate(entries)
        if not (lower_bounds[index] <= theta0[index] <= upper_bounds[index])
    ]
    if outside_labels:
        prefix = (
            "Automatic starting values lie outside the parameter bounds"
            if initial_values is None
            else "Starting values lie outside the parameter bounds"
        )
        return fail(
            f"{prefix} for: {', '.join(outside_labels)}. Provide starting values within the bounds."
        )

    global_start = {
        name: fixed[name] if name in fixed else shared_start[name] for name in global_param_names
    }
    shared_index = {name: index for index, (y_index, name) in enumerate(entries) if y_index is None}
    per_y_index = {
        (y_index, name): index
        for index, (y_index, name) in enumerate(entries)
        if y_index is not None
    }

    def residual(theta: np.ndarray) -> np.ndarray:
        residual_parts: list[np.ndarray] = []
        for y_index, (_, weighted) in enumerate(prepared):
            values: dict[str, float] = {}
            for name in all_names:
                if name in fixed:
                    values[name] = fixed[name]
                elif name in shared_set:
                    values[name] = float(theta[shared_index[name]])
                else:
                    values[name] = float(theta[per_y_index[(y_index, name)]])
            predicted = resolved.evaluate(weighted.xs, values)
            if not bool(np.all(np.isfinite(predicted))):
                raise _NonFiniteModel
            residual_parts.append(
                np.asarray(
                    np.sqrt(weighted.weights) * (weighted.ys - predicted),
                    dtype=float,
                )
            )
        return np.concatenate(residual_parts)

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
        return fail(
            "The curve could not be evaluated with these data and starting values.",
            global_start,
        )
    except (ValueError, FloatingPointError, np.linalg.LinAlgError):
        return fail("The fit could not be computed with these data.", global_start)
    if not bool(result.success):
        return fail(
            "The fit did not converge. Check that the equation matches the data, "
            "or try other starting values.",
            global_start,
        )

    theta = np.asarray(result.x, dtype=float)
    if not bool(np.all(np.isfinite(theta))):
        return fail("The fit did not produce finite parameter values.", global_start)
    shared_values = {name: float(theta[shared_index[name]]) for name in shared_names}
    per_y_values = [
        {name: float(theta[per_y_index[(y_index, name)]]) for name in per_y_names}
        for y_index in range(len(series))
    ]
    evaluator = GlobalCurveEvaluator(
        resolved.evaluate,
        all_names,
        fixed,
        shared_set,
        shared_index,
        per_y_index,
    )
    raw_y_residuals: list[np.ndarray] = []
    weighted_y_residuals: list[np.ndarray] = []
    for y_index, (_, weighted) in enumerate(prepared):
        predicted = evaluator.curve(y_index, weighted.xs, theta)
        raw = weighted.ys - predicted
        raw_y_residuals.append(raw)
        weighted_y_residuals.append(np.sqrt(weighted.weights) * raw)
    residuals_all = np.concatenate(weighted_y_residuals)
    pooled_y = np.concatenate([weighted.ys for _, weighted in prepared])
    pooled_raw_residuals = np.concatenate(raw_y_residuals)
    pooled_weights = np.concatenate([weighted.weights for _, weighted in prepared])

    rss, r_squared = weighted_fit_stats(pooled_y, pooled_raw_residuals, pooled_weights)
    df = total_n - fitted_count
    sigma2 = rss / df
    residual_se = math.sqrt(sigma2)
    adjusted_r_squared = (
        1.0 - (1.0 - r_squared) * (total_n - 1) / df if r_squared is not None else None
    )

    jacobian = np.asarray(result.jac, dtype=float)
    standard_errors: list[float] | None = None
    covariance_matrix: np.ndarray | None = None
    note: str | None = None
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
            "Parameter standard errors could not be computed because the fit is poorly determined."
        )

    bound_notes: list[str] = []
    for index, (y_index, name) in enumerate(entries):
        estimate = float(theta[index])
        label = name if y_index is None else f"{series[y_index].title}: {name}"
        if near_bound(estimate, lower_bounds[index]):
            bound_notes.append(
                f"Estimate for {label} is at its lower bound; its standard error and "
                "confidence interval do not account for the bound."
            )
        elif near_bound(estimate, upper_bounds[index]):
            bound_notes.append(
                f"Estimate for {label} is at its upper bound; its standard error and "
                "confidence interval do not account for the bound."
            )
    if bound_notes:
        bound_note = " ".join(bound_notes)
        note = f"{note} {bound_note}" if note else bound_note
    if excluded_total > 0:
        weight_note = weighted_out_note(excluded_total)
        note = f"{note} {weight_note}" if note else weight_note
    if domain_total > 0:
        domain_note = domain_out_note(domain_total, equation)
        note = f"{note} {domain_note}" if note else domain_note

    t_critical = (
        float(stats.t.ppf((1.0 + confidence_level) / 2.0, df))
        if standard_errors is not None
        else 0.0
    )
    profile_cis: list[tuple[float | None, float | None]] | None = None
    if ci_method == "profile" and standard_errors is not None and covariance_matrix is not None:

        def profile_residual(trial: np.ndarray) -> np.ndarray | None:
            try:
                return residual(trial)
            except _NonFiniteModel:
                return None

        profile_cis = profile_intervals(
            profile_residual,
            theta,
            lower_bounds,
            upper_bounds,
            standard_errors,
            residual_se,
            t_critical,
        )
        failed_labels = [
            name if y_index is None else f"{series[y_index].title}: {name}"
            for (y_index, name), interval in zip(entries, profile_cis, strict=True)
            if interval == (None, None)
        ]
        profile_note = failed_profile_note(failed_labels)
        if profile_note is not None:
            note = f"{note} {profile_note}" if note else profile_note

    def error_for(index: int) -> float | None:
        return standard_errors[index] if standard_errors is not None else None

    def ci_for(index: int) -> tuple[float | None, float | None] | None:
        return profile_cis[index] if profile_cis is not None else None

    global_parameters: list[NonlinearParameterResult] = []
    for name in global_param_names:
        if name in fixed:
            global_parameters.append(
                NonlinearParameterResult(
                    name=name,
                    estimate=fixed[name],
                    fixed=True,
                )
            )
        else:
            index = shared_index[name]
            global_parameters.append(
                parameter_result(
                    name,
                    shared_values[name],
                    error_for(index),
                    df,
                    t_critical,
                    ci_for(index),
                )
            )

    global_y_results: list[NonlinearGlobalYResult] = []
    curves_missing = False
    bands_missing = False
    prediction_bands_missing = False
    for y_index, (item, weighted) in enumerate(prepared):
        residuals_list = [float(value) for value in weighted_y_residuals[y_index]]
        normality = shapiro_wilk(np.asarray(residuals_list, dtype=float))
        runs_test = sign_runs_test(residuals_list)
        _, group_r2 = weighted_fit_stats(weighted.ys, raw_y_residuals[y_index], weighted.weights)
        grid = np.linspace(
            float(weighted.xs.min()),
            float(weighted.xs.max()),
            CURVE_GRID_POINTS,
        )
        curve_predicted = evaluator.curve(y_index, grid, theta)
        if bool(np.all(np.isfinite(curve_predicted))):
            curve = [
                NonlinearCurvePoint(x=float(grid_x), y=float(grid_y))
                for grid_x, grid_y in zip(grid, curve_predicted, strict=True)
            ]
        else:
            curve = []
            curves_missing = True
        confidence_band = band_points_for_function(
            partial(evaluator.curve, y_index, grid),
            grid,
            curve_predicted,
            theta,
            covariance_matrix,
            t_critical,
        )
        if not confidence_band:
            bands_missing = True
        prediction_band = (
            band_points_for_function(
                partial(evaluator.curve, y_index, grid),
                grid,
                curve_predicted,
                theta,
                covariance_matrix,
                t_critical,
                residual_se**2,
            )
            if weight_by == "none"
            else []
        )
        if weight_by == "none" and not prediction_band:
            prediction_bands_missing = True
        interpolations: list[NonlinearInterpolationResult] = []
        if interpolation_y:
            interpolations = [
                NonlinearInterpolationResult.model_validate(point, from_attributes=True)
                for point in interpolate_curve(
                    partial(evaluator.curve, y_index),
                    float(weighted.xs.min()),
                    float(weighted.xs.max()),
                    theta,
                    covariance_matrix,
                    t_critical,
                    interpolation_y,
                )
            ]
        global_y_results.append(
            NonlinearGlobalYResult(
                column_index=item.column_index,
                title=item.title,
                n_pairs=item.n_pairs,
                missing_pairs=item.missing_pairs,
                non_numeric_pairs=item.non_numeric_pairs,
                weighted_out_pairs=weighted_counts[y_index],
                domain_out_pairs=domain_counts[y_index],
                x_title=x_title,
                initial_values=per_y_start[y_index],
                parameters=[
                    parameter_result(
                        name,
                        per_y_values[y_index][name],
                        error_for(per_y_index[(y_index, name)]),
                        df,
                        t_critical,
                        ci_for(per_y_index[(y_index, name)]),
                    )
                    for name in per_y_names
                ],
                r_squared=group_r2,
                curve=curve,
                confidence_band=[
                    NonlinearBandPoint.model_validate(point, from_attributes=True)
                    for point in confidence_band
                ],
                prediction_band=[
                    NonlinearBandPoint.model_validate(point, from_attributes=True)
                    for point in prediction_band
                ],
                residual_points=[
                    NonlinearResidualPoint.model_validate(point, from_attributes=True)
                    for point in build_residual_points(
                        weighted.xs,
                        weighted.ys,
                        raw_y_residuals[y_index],
                        residual_se,
                        diagnostic_residuals=weighted_y_residuals[y_index],
                    )
                ],
                interpolations=interpolations,
                diagnostics=ResidualDiagnostics(
                    shapiro_wilk_statistic=(normality.statistic if normality.available else None),
                    shapiro_wilk_p_value=(normality.p_value if normality.available else None),
                    runs=runs_test.runs,
                    expected_runs=runs_test.expected_runs,
                    runs_z=runs_test.runs_z,
                    runs_p_value=runs_test.p_value,
                    residuals=residuals_list,
                ),
            )
        )
    if curves_missing:
        curve_note = "The fitted curve is not finite over part of the observed X range."
        note = f"{note} {curve_note}" if note else curve_note
    if bands_missing:
        band_note = "Confidence bands are not available."
        note = f"{note} {band_note}" if note else band_note
    if weight_by != "none":
        prediction_note = "Prediction bands are not available for weighted fits."
        note = f"{note} {prediction_note}" if note else prediction_note
    elif prediction_bands_missing:
        prediction_note = "Prediction bands are not available."
        note = f"{note} {prediction_note}" if note else prediction_note

    numeric_values: list[float | None] = [
        r_squared,
        adjusted_r_squared,
        residual_se,
        *[float(value) for value in residuals_all],
    ]
    if not all(value is None or math.isfinite(value) for value in numeric_values) or not all(
        math.isfinite(point.y) for yr in global_y_results for point in yr.curve
    ):
        return fail("The fit did not produce finite results.", global_start)

    pooled_normality = shapiro_wilk(residuals_all)
    fit = NonlinearGlobalFitResult(
        available=True,
        equation=resolved.equation,
        equation_label=resolved.label,
        formula=resolved.formula,
        n=total_n,
        y_count=len(series),
        parameter_count=len(all_names),
        fitted_parameter_count=fitted_count,
        residual_degrees_of_freedom=df,
        initial_values=global_start,
        parameters=global_parameters,
        r_squared=r_squared,
        adjusted_r_squared=adjusted_r_squared,
        residual_standard_error=residual_se,
        note=note,
    )
    return GlobalFitComputation(
        fit=fit,
        y_results=global_y_results,
        pooled_normality=pooled_normality,
    )


__all__ = ["fit_global_nonlinear"]
