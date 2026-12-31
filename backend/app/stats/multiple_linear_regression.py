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
    leverage_threshold = (
        3.0 * coefficient_count / fit.n
        if fit.residual_degrees_of_freedom is not None
        and fit.residual_degrees_of_freedom >= 1
        and fit.n > 0
        else None
    )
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
            leverage_flagged=(
                leverage_threshold is not None and leverage > leverage_threshold
            ),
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
    leverage_threshold_text = (
        f"{leverage_threshold:.4g}" if leverage_threshold is not None else "undefined"
    )
    note_parts.append(
        f"Pairs are flagged when |standardized residual| > "
        f"{STANDARDIZED_RESIDUAL_THRESHOLD:g}, Cook's distance > "
        f"{threshold:.4g}, or leverage > {leverage_threshold_text} "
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
