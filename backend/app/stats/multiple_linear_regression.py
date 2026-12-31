"""Pure computation for multiple linear regression."""

from __future__ import annotations

import numpy as np

from app.stats.column_data import cell_at, classify_cell
from app.stats.common import shapiro_wilk, sign_runs_test
from app.stats.multiple_linear_regression_checks import build_checks
from app.stats.multiple_linear_regression_fit import (
    STANDARDIZED_RESIDUAL_THRESHOLD,
    VIF_THRESHOLD,
    FittedCoefficient,
    MultipleLinearFit,
    fit_multiple_linear,
)
from app.stats.multiple_linear_regression_models import (
    CoefficientResult,
    MultipleLinearInfluenceDiagnostics,
    MultipleLinearRegressionDiagnostics,
    MultipleLinearRegressionFitResult,
    MultipleLinearRegressionInput,
    MultipleLinearRegressionInputError,
    MultipleLinearRegressionParams,
    MultipleLinearRegressionResult,
    MultipleLinearRegressionYResult,
    MultipleLinearResidualPoint,
)


def _coefficient_results(
    fit_coefficients: tuple[FittedCoefficient, ...],
    terms: list[str],
    variance_inflation_factors: tuple[float, ...],
) -> list[CoefficientResult]:
    return [
        CoefficientResult(
            term=term,
            estimate=coefficient.estimate,
            standard_error=coefficient.standard_error,
            t=coefficient.t,
            p_value=coefficient.p_value,
            ci_lower=coefficient.ci_lower,
            ci_upper=coefficient.ci_upper,
            vif=vif,
        )
        for term, coefficient, vif in zip(
            terms, fit_coefficients, [None, *variance_inflation_factors], strict=True
        )
    ]


def _influence_results(
    fit: MultipleLinearFit,
) -> tuple[list[MultipleLinearResidualPoint], MultipleLinearInfluenceDiagnostics]:
    if not fit.available or fit.cooks_distance_threshold is None:
        return [], MultipleLinearInfluenceDiagnostics(
            available=False,
            note=fit.note or "Regression is not available.",
        )
    threshold = fit.cooks_distance_threshold
    coefficient_count = fit.predictor_count + 1
    leverage_threshold: float = 3.0 * coefficient_count / fit.n
    points = [
        MultipleLinearResidualPoint(
            fitted=fitted,
            leverage=leverage,
            residual=residual,
            standardized_residual=standardized,
            cooks_distance=cooks,
            standardized_residual_flagged=(
                standardized is not None and abs(standardized) > STANDARDIZED_RESIDUAL_THRESHOLD
            ),
            cooks_distance_flagged=cooks is not None and cooks > threshold,
            leverage_flagged=leverage > leverage_threshold,
        )
        for fitted, leverage, residual, standardized, cooks in zip(
            fit.fitted,
            fit.leverage,
            fit.residuals,
            fit.standardized_residuals,
            fit.cooks_distances,
            strict=True,
        )
    ]
    standardized_flagged = [
        index for index, point in enumerate(points, start=1) if point.standardized_residual_flagged
    ]
    cooks_flagged = [
        index for index, point in enumerate(points, start=1) if point.cooks_distance_flagged
    ]
    leverage_flagged = [
        index for index, point in enumerate(points, start=1) if point.leverage_flagged
    ]
    note_parts: list[str] = []
    if fit.residual_standard_error == 0.0:
        note_parts.append(
            "Residual standard error is zero; standardized residuals and "
            "Cook's distance are undefined."
        )
    elif any(leverage >= 1.0 for leverage in fit.leverage):
        note_parts.append(
            "A point has leverage 1; its standardized residual and Cook's distance are undefined."
        )
    note_parts.append(
        f"Pairs are flagged when |standardized residual| > "
        f"{STANDARDIZED_RESIDUAL_THRESHOLD:g}, Cook's distance > "
        f"{threshold:.4g}, or leverage > {leverage_threshold:.4g} "
        f"(Cook's threshold = F(0.5; {coefficient_count}, "
        f"{fit.residual_degrees_of_freedom}) from R influence.measures; "
        f"leverage threshold = 3 * p / n from R influence.measures)."
    )
    flagged_parts: list[str] = []
    if standardized_flagged:
        flagged_parts.append(
            "standardized residual " + ", ".join(str(index) for index in standardized_flagged)
        )
    if cooks_flagged:
        flagged_parts.append("Cook's distance " + ", ".join(str(index) for index in cooks_flagged))
    if leverage_flagged:
        flagged_parts.append("leverage " + ", ".join(str(index) for index in leverage_flagged))
    if flagged_parts:
        note_parts.append("Flagged pairs: " + "; ".join(flagged_parts) + ".")
    else:
        note_parts.append("No pairs are flagged.")
    return points, MultipleLinearInfluenceDiagnostics(
        available=True,
        standardized_residual_threshold=STANDARDIZED_RESIDUAL_THRESHOLD,
        cooks_distance_threshold=threshold,
        leverage_threshold=leverage_threshold,
        note=" ".join(note_parts),
    )


def compute_multiple_linear_regression(
    data: MultipleLinearRegressionInput,
    params: MultipleLinearRegressionParams,
) -> MultipleLinearRegressionResult:
    if data.kind != "xy":
        raise MultipleLinearRegressionInputError(
            "Multiple linear regression is supported for XY tables."
        )
    if not data.columns:
        raise MultipleLinearRegressionInputError("The table has no columns.")
    if any(column.role not in {"x", "y"} for column in data.columns):
        raise MultipleLinearRegressionInputError("XY tables only allow x and y columns.")

    x_indices = [i for i, c in enumerate(data.columns) if c.role == "x"]
    y_indices = [i for i, c in enumerate(data.columns) if c.role == "y"]
    if len(x_indices) < 2:
        raise MultipleLinearRegressionInputError(
            "Multiple linear regression requires at least two X columns; "
            f"this table has {len(x_indices)}."
        )
    if not y_indices:
        raise MultipleLinearRegressionInputError(
            "Multiple linear regression requires at least one Y column."
        )

    x_titles = [data.columns[index].title for index in x_indices]
    terms = ["Intercept", *x_titles]
    y_results: list[MultipleLinearRegressionYResult] = []
    for y_index in y_indices:
        predictor_rows: list[list[float]] = []
        responses: list[float] = []
        missing_rows = 0
        non_numeric_rows = 0
        for row in data.rows:
            x_values: list[float] = []
            complete = True
            non_numeric = False
            for index in x_indices:
                kind, value = classify_cell(cell_at(row, index))
                if kind == "non_numeric":
                    non_numeric = True
                    complete = False
                elif kind == "missing" or value is None:
                    complete = False
                else:
                    x_values.append(value)
            y_kind, y_value = classify_cell(cell_at(row, y_index))
            if y_kind == "non_numeric":
                non_numeric = True
            if y_kind == "missing" or y_value is None:
                complete = False
            if complete and y_value is not None:
                predictor_rows.append(x_values)
                responses.append(y_value)
            elif non_numeric:
                non_numeric_rows += 1
            else:
                missing_rows += 1

        n_rows = len(responses)
        predictors_array = np.asarray(predictor_rows, dtype=float).reshape(n_rows, len(x_indices))
        response_array = np.asarray(responses, dtype=float)
        fit = fit_multiple_linear(predictors_array, response_array, params.confidence_level)
        residuals_list = list(fit.residuals) if fit.available else []
        shapiro_stat = None
        shapiro_p = None
        if len(residuals_list) >= 3:
            normality = shapiro_wilk(np.asarray(residuals_list, dtype=float))
            if normality.available:
                shapiro_stat = normality.statistic
                shapiro_p = normality.p_value
        runs_test = sign_runs_test(residuals_list)
        coefficients = (
            _coefficient_results(fit.coefficients, terms, fit.variance_inflation_factors)
            if fit.available
            else []
        )
        residual_points, influence = _influence_results(fit)

        # Refit omitting flagged points.
        refit_omitted_indices: list[int] = []
        refit_regression: MultipleLinearRegressionFitResult | None = None
        refit_influence: MultipleLinearInfluenceDiagnostics | None = None
        notes: list[str] = []
        if params.refit_omitting_flagged:
            if not influence.available:
                notes.append("Refit not possible: influence diagnostics are unavailable.")
            elif not fit.available:
                notes.append("Refit not possible: regression is unavailable.")
            else:
                current_predictors = [list(row) for row in predictor_rows]
                current_responses = list(responses)
                current_indices = list(range(len(responses)))
                current_points = residual_points
                cumulative_omitted: list[int] = []
                rounds = 0
                last_fit: MultipleLinearFit | None = None
                last_influence: MultipleLinearInfluenceDiagnostics | None = None
                last_points: list[MultipleLinearResidualPoint] = []
                stopped_early = False
                while rounds < params.refit_max_rounds:
                    omitted_local = [
                        i + 1
                        for i, point in enumerate(current_points)
                        if (
                            point.standardized_residual_flagged
                            or point.cooks_distance_flagged
                            or point.leverage_flagged
                        )
                    ]
                    if not omitted_local:
                        break
                    omitted_original = [current_indices[i - 1] + 1 for i in omitted_local]
                    omitted_set = set(omitted_local)
                    keep_local = [
                        i for i in range(len(current_predictors)) if (i + 1) not in omitted_set
                    ]
                    if len(keep_local) < len(x_indices) + 1:
                        notes.append(
                            "Refit not possible: too few rows remain after omitting flagged points."
                        )
                        stopped_early = True
                        break
                    refit_predictors = np.asarray(
                        [current_predictors[i] for i in keep_local], dtype=float
                    ).reshape(len(keep_local), len(x_indices))
                    refit_responses = np.asarray(
                        [current_responses[i] for i in keep_local], dtype=float
                    )
                    new_fit = fit_multiple_linear(
                        refit_predictors, refit_responses, params.confidence_level
                    )
                    new_residual_points, new_influence = _influence_results(new_fit)
                    rounds += 1
                    cumulative_omitted = sorted(set(cumulative_omitted + omitted_original))
                    current_indices = [current_indices[i] for i in keep_local]
                    current_predictors = [current_predictors[i] for i in keep_local]
                    current_responses = [current_responses[i] for i in keep_local]
                    last_fit = new_fit
                    last_influence = new_influence
                    last_points = new_residual_points
                    if not new_fit.available or not new_influence.available:
                        break
                    current_points = new_residual_points
                if rounds == 0 and not stopped_early:
                    notes.append("No points are flagged; refit omitted.")
                elif rounds > 0:
                    omitted_text = ", ".join(str(i) for i in cumulative_omitted)
                    notes.append(f"Refit omitting flagged points {omitted_text}.")
                    if rounds > 1:
                        notes.append(f"Refit completed in {rounds} round(s).")
                    if (
                        rounds >= params.refit_max_rounds
                        and last_influence is not None
                        and last_influence.available
                        and any(
                            p.standardized_residual_flagged
                            or p.cooks_distance_flagged
                            or p.leverage_flagged
                            for p in last_points
                        )
                    ):
                        notes.append(
                            "Refit stopped after reaching the round cap of "
                            f"{params.refit_max_rounds}."
                        )
                    if last_fit is not None and last_fit.available:
                        refit_coefficients = _coefficient_results(
                            last_fit.coefficients, terms, last_fit.variance_inflation_factors
                        )
                        refit_regression = MultipleLinearRegressionFitResult(
                            available=last_fit.available,
                            n=len(current_responses),
                            predictor_count=len(x_indices),
                            residual_degrees_of_freedom=last_fit.residual_degrees_of_freedom,
                            r_squared=last_fit.r_squared,
                            adjusted_r_squared=last_fit.adjusted_r_squared,
                            residual_standard_error=last_fit.residual_standard_error,
                            f_statistic=last_fit.f_statistic,
                            f_p_value=last_fit.f_p_value,
                            vif_threshold=VIF_THRESHOLD,
                            coefficients=refit_coefficients,
                            note=last_fit.note,
                        )
                    refit_omitted_indices = cumulative_omitted
                    refit_influence = last_influence

        y_results.append(
            MultipleLinearRegressionYResult(
                column_index=y_index,
                title=data.columns[y_index].title,
                n_rows=n_rows,
                missing_rows=missing_rows,
                non_numeric_rows=non_numeric_rows,
                regression=MultipleLinearRegressionFitResult(
                    available=fit.available,
                    n=n_rows,
                    predictor_count=len(x_indices),
                    residual_degrees_of_freedom=fit.residual_degrees_of_freedom,
                    r_squared=fit.r_squared,
                    adjusted_r_squared=fit.adjusted_r_squared,
                    residual_standard_error=fit.residual_standard_error,
                    f_statistic=fit.f_statistic,
                    f_p_value=fit.f_p_value,
                    vif_threshold=VIF_THRESHOLD if fit.available else None,
                    coefficients=coefficients,
                    note=fit.note,
                ),
                diagnostics=MultipleLinearRegressionDiagnostics(
                    shapiro_wilk_statistic=shapiro_stat,
                    shapiro_wilk_p_value=shapiro_p,
                    runs=runs_test.runs,
                    expected_runs=runs_test.expected_runs,
                    runs_z=runs_test.runs_z,
                    runs_p_value=runs_test.p_value,
                    residuals=residuals_list,
                ),
                influence=influence,
                residual_points=residual_points,
                refit_omitted_indices=refit_omitted_indices,
                refit_regression=refit_regression,
                refit_influence=refit_influence,
                notes=notes,
            )
        )

    checks = build_checks(y_results, params)
    return MultipleLinearRegressionResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        x_column_indices=x_indices,
        x_column_titles=x_titles,
        y_results=y_results,
        checks=checks,
        summary=_summary(y_results),
    )


def _summary(y_results: list[MultipleLinearRegressionYResult]) -> str:
    parts = []
    for yr in y_results:
        fit = yr.regression
        if fit.available and fit.r_squared is not None:
            f_part = f", F = {fit.f_statistic:.4g}" if fit.f_statistic is not None else ""
            parts.append(f"{yr.title}: R squared = {fit.r_squared:.4g}{f_part} (n = {yr.n_rows}).")
        else:
            parts.append(f"{yr.title}: not available (n = {yr.n_rows}).")
    return " ".join(parts)


__all__ = ["MultipleLinearRegressionInputError", "compute_multiple_linear_regression"]
