"""Logistic regression on Multiple variables tables."""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from app.stats.column_data import cell_at, classify_cell
from app.stats.logistic_regression_checks import build_logistic_checks
from app.stats.logistic_regression_fit import fit_logistic
from app.stats.logistic_regression_models import (
    LogisticCoefficient,
    LogisticOutcome,
    LogisticOverall,
    LogisticPredictor,
    LogisticRegressionInput,
    LogisticRegressionInputError,
    LogisticRegressionParams,
    LogisticRegressionResult,
)
from app.stats.logistic_regression_summary import build_logistic_summary


def _cell_text(row: list[str | None], index: int) -> str:
    value = cell_at(row, index)
    return "" if value is None else value.strip()


def _reference_map(params: LogisticRegressionParams) -> dict[int, str]:
    references: dict[int, str] = {}
    for entry in params.reference_levels:
        level = entry.level.strip()
        if not level:
            raise LogisticRegressionInputError("Reference levels cannot be blank.")
        if entry.column_index in references:
            raise LogisticRegressionInputError(
                f"Column {entry.column_index + 1} has more than one reference level."
            )
        references[entry.column_index] = level
    return references


def _validate_selection(
    data: LogisticRegressionInput, params: LogisticRegressionParams
) -> tuple[int, list[int]]:
    if data.kind != "multiple_variables":
        raise LogisticRegressionInputError(
            "Logistic regression is supported for Multiple variables tables."
        )
    if not data.columns:
        raise LogisticRegressionInputError("The table has no columns.")
    if any(column.role != "value" for column in data.columns):
        raise LogisticRegressionInputError("Multiple variables tables only allow value columns.")
    column_count = len(data.columns)
    outcome_index = params.outcome_column
    if outcome_index >= column_count:
        raise LogisticRegressionInputError(
            f"Outcome column index {outcome_index} is outside the table."
        )
    predictor_indices = params.predictor_columns
    if not predictor_indices:
        raise LogisticRegressionInputError("Choose at least one predictor column.")
    if len(set(predictor_indices)) != len(predictor_indices):
        raise LogisticRegressionInputError("Predictor columns cannot repeat.")
    for index in predictor_indices:
        if index < 0 or index >= column_count:
            raise LogisticRegressionInputError(
                f"Predictor column index {index} is outside the table."
            )
        if index == outcome_index:
            raise LogisticRegressionInputError(
                "The outcome column cannot also be a predictor column."
            )
    return outcome_index, predictor_indices


def _is_numeric_column(used_rows: list[list[str | None]], index: int) -> bool:
    kinds = [classify_cell(cell_at(row, index))[0] for row in used_rows]
    return all(kind == "value" for kind in kinds)


def _unavailable_result(
    data: LogisticRegressionInput,
    params: LogisticRegressionParams,
    note: str,
    *,
    outcome: LogisticOutcome | None,
    predictors: list[LogisticPredictor],
    n_rows_used: int,
    n_rows_excluded: int,
    n_events: int,
    n_non_events: int,
) -> LogisticRegressionResult:
    result = LogisticRegressionResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        outcome=outcome,
        predictors=predictors,
        available=False,
        note=note,
        n_rows_used=n_rows_used,
        n_rows_excluded=n_rows_excluded,
        n_events=n_events,
        n_non_events=n_non_events,
    )
    result.checks = build_logistic_checks(result)
    result.summary = build_logistic_summary(result)
    return result


def compute_logistic_regression(
    data: LogisticRegressionInput, params: LogisticRegressionParams
) -> LogisticRegressionResult:
    """Fit binary logistic regression with explicit categorical reference levels."""
    outcome_index, predictor_indices = _validate_selection(data, params)
    references = _reference_map(params)
    selected_indices = [outcome_index, *predictor_indices]
    for column_index in references:
        if column_index not in selected_indices:
            raise LogisticRegressionInputError(
                f"Reference level given for unused column index {column_index}."
            )

    used_rows = [
        row for row in data.rows if all(_cell_text(row, index) != "" for index in selected_indices)
    ]
    n_rows_excluded = len(data.rows) - len(used_rows)
    if not used_rows:
        raise LogisticRegressionInputError(
            "No rows have complete values for the outcome and predictor columns."
        )

    outcome_title = data.columns[outcome_index].title
    outcome_levels = sorted({_cell_text(row, outcome_index) for row in used_rows})
    if len(outcome_levels) != 2:
        raise LogisticRegressionInputError(
            f"Outcome column '{outcome_title}' must have exactly two levels; "
            f"found {len(outcome_levels)}."
        )
    if outcome_index in references:
        outcome_reference = references[outcome_index]
    else:
        raise LogisticRegressionInputError(
            f"Outcome column '{outcome_title}' needs an explicit reference level."
        )
    if outcome_reference not in outcome_levels:
        raise LogisticRegressionInputError(
            f"Reference level '{outcome_reference}' for outcome column '{outcome_title}' "
            f"is not in the data levels: {', '.join(outcome_levels)}."
        )
    event_level = next(level for level in outcome_levels if level != outcome_reference)
    outcome = LogisticOutcome(
        column_index=outcome_index,
        column=outcome_title,
        levels=outcome_levels,
        reference_level=outcome_reference,
        event_level=event_level,
    )
    response = np.asarray(
        [1.0 if _cell_text(row, outcome_index) == event_level else 0.0 for row in used_rows],
        dtype=float,
    )
    n_events = int(np.sum(response == 1.0))
    n_non_events = len(used_rows) - n_events

    predictors: list[LogisticPredictor] = []
    design_columns: list[np.ndarray] = [np.ones(len(used_rows), dtype=float)]
    coefficient_meta: list[
        tuple[str, int | None, str | None, str | None, str | None, str | None]
    ] = [("Intercept", None, None, None, None, None)]
    for index in predictor_indices:
        title = data.columns[index].title
        if _is_numeric_column(used_rows, index):
            if index in references:
                raise LogisticRegressionInputError(
                    f"Column '{title}' is numeric; do not choose a reference level."
                )
            predictors.append(LogisticPredictor(column_index=index, column=title, coding="numeric"))
            values = [float(_cell_text(row, index)) for row in used_rows]
            design_columns.append(np.asarray(values, dtype=float))
            coefficient_meta.append((title, index, title, "numeric", None, None))
        else:
            levels = sorted({_cell_text(row, index) for row in used_rows})
            if len(levels) < 2:
                return _unavailable_result(
                    data,
                    params,
                    f"Categorical predictor '{title}' needs at least two levels.",
                    outcome=outcome,
                    predictors=predictors,
                    n_rows_used=len(used_rows),
                    n_rows_excluded=n_rows_excluded,
                    n_events=n_events,
                    n_non_events=n_non_events,
                )
            if index not in references:
                raise LogisticRegressionInputError(
                    f"Categorical predictor '{title}' needs an explicit reference level."
                )
            reference = references[index]
            if reference not in levels:
                raise LogisticRegressionInputError(
                    f"Reference level '{reference}' for predictor '{title}' is not in the "
                    f"data levels: {', '.join(levels)}."
                )
            predictors.append(
                LogisticPredictor(
                    column_index=index,
                    column=title,
                    coding="categorical",
                    levels=levels,
                    reference_level=reference,
                )
            )
            for level in levels:
                if level == reference:
                    continue
                indicator = [1.0 if _cell_text(row, index) == level else 0.0 for row in used_rows]
                design_columns.append(np.asarray(indicator, dtype=float))
                coefficient_meta.append(
                    (
                        f"{title}: {level} vs {reference}",
                        index,
                        title,
                        "categorical",
                        level,
                        reference,
                    )
                )

    if n_events == 0 or n_non_events == 0:
        return _unavailable_result(
            data,
            params,
            "Logistic regression needs both outcome levels in the complete rows.",
            outcome=outcome,
            predictors=predictors,
            n_rows_used=len(used_rows),
            n_rows_excluded=n_rows_excluded,
            n_events=n_events,
            n_non_events=n_non_events,
        )

    parameter_count = len(coefficient_meta)
    if len(used_rows) <= parameter_count:
        return _unavailable_result(
            data,
            params,
            f"At least {parameter_count + 1} complete rows are required for "
            f"{parameter_count} parameters; found {len(used_rows)}.",
            outcome=outcome,
            predictors=predictors,
            n_rows_used=len(used_rows),
            n_rows_excluded=n_rows_excluded,
            n_events=n_events,
            n_non_events=n_non_events,
        )

    design = np.column_stack(design_columns)
    fit = fit_logistic(design, response)
    if not fit.available:
        return _unavailable_result(
            data,
            params,
            fit.note or "Logistic regression could not be computed for these data.",
            outcome=outcome,
            predictors=predictors,
            n_rows_used=len(used_rows),
            n_rows_excluded=n_rows_excluded,
            n_events=n_events,
            n_non_events=n_non_events,
        )

    z_critical = float(stats.norm.ppf(1.0 - (1.0 - params.confidence_level) / 2.0))
    coefficients: list[LogisticCoefficient] = []
    for meta, estimate, standard_error in zip(
        coefficient_meta, fit.estimates, fit.standard_errors, strict=True
    ):
        z_value = estimate / standard_error
        p_value = float(2.0 * stats.norm.sf(abs(z_value)))
        ci_lower = estimate - z_critical * standard_error
        ci_upper = estimate + z_critical * standard_error
        try:
            odds_ratio = math.exp(estimate)
            or_ci_lower = math.exp(ci_lower)
            or_ci_upper = math.exp(ci_upper)
        except OverflowError:
            return _unavailable_result(
                data,
                params,
                "Logistic regression could not be computed for these data.",
                outcome=outcome,
                predictors=predictors,
                n_rows_used=len(used_rows),
                n_rows_excluded=n_rows_excluded,
                n_events=n_events,
                n_non_events=n_non_events,
            )
        term_value, coef_column_index, coef_column, coef_coding, coef_level, coef_reference = meta
        coefficients.append(
            LogisticCoefficient(
                term=term_value,
                column_index=coef_column_index,
                column=coef_column,
                coding=coef_coding,  # type: ignore[arg-type]
                level=coef_level,
                reference_level=coef_reference,
                estimate=estimate,
                standard_error=standard_error,
                z=z_value,
                p_value=p_value,
                ci_lower=ci_lower,
                ci_upper=ci_upper,
                odds_ratio=odds_ratio,
                or_ci_lower=or_ci_lower,
                or_ci_upper=or_ci_upper,
            )
        )

    log_likelihood = fit.log_likelihood
    null_log_likelihood = fit.null_log_likelihood
    assert log_likelihood is not None and null_log_likelihood is not None
    degrees = parameter_count - 1
    llr_statistic = 2.0 * (log_likelihood - null_log_likelihood)
    llr_p_value = float(stats.chi2.sf(llr_statistic, degrees))
    if not all(
        math.isfinite(value)
        for value in (log_likelihood, null_log_likelihood, llr_statistic, llr_p_value)
    ):
        return _unavailable_result(
            data,
            params,
            "Logistic regression could not be computed for these data.",
            outcome=outcome,
            predictors=predictors,
            n_rows_used=len(used_rows),
            n_rows_excluded=n_rows_excluded,
            n_events=n_events,
            n_non_events=n_non_events,
        )

    result = LogisticRegressionResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        outcome=outcome,
        predictors=predictors,
        available=True,
        n_rows_used=len(used_rows),
        n_rows_excluded=n_rows_excluded,
        n_events=n_events,
        n_non_events=n_non_events,
        residual_degrees_of_freedom=len(used_rows) - parameter_count,
        coefficients=coefficients,
        log_likelihood=log_likelihood,
        null_log_likelihood=null_log_likelihood,
        null_deviance=-2.0 * null_log_likelihood,
        residual_deviance=-2.0 * log_likelihood,
        aic=-2.0 * log_likelihood + 2.0 * parameter_count,
        mcfadden_r2=1.0 - log_likelihood / null_log_likelihood,
        overall=LogisticOverall(statistic=llr_statistic, df=degrees, p_value=llr_p_value),
    )
    result.checks = build_logistic_checks(result)
    result.summary = build_logistic_summary(result)
    return result


__all__ = [
    "LogisticRegressionParams",
    "LogisticRegressionInput",
    "LogisticRegressionInputError",
    "LogisticRegressionResult",
    "compute_logistic_regression",
]
