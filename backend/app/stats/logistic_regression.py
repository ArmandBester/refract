"""Logistic regression on Multiple variables tables."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

import numpy as np
from scipy import stats

from app.stats.column_data import cell_at, classify_cell
from app.stats.logistic_regression_checks import build_logistic_checks
from app.stats.logistic_regression_fit import COMPUTE_NOTE, fit_logistic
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


@dataclass(frozen=True)
class _CoefficientMeta:
    term: str
    column_index: int | None
    column: str | None
    coding: Literal["numeric", "categorical"] | None
    level: str | None
    reference_level: str | None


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
                f"Column index {entry.column_index} has more than one reference level."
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
    if outcome_index < 0 or outcome_index >= column_count:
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


def _prepare_predictors(
    data: LogisticRegressionInput,
    used_rows: list[list[str | None]],
    predictor_indices: list[int],
    references: dict[int, str],
) -> list[tuple[LogisticPredictor, list[float] | None]]:
    prepared: list[tuple[LogisticPredictor, list[float] | None]] = []
    for index in predictor_indices:
        title = data.columns[index].title
        if _is_numeric_column(used_rows, index):
            if index in references:
                raise LogisticRegressionInputError(
                    f"Column '{title}' is numeric; do not choose a reference level."
                )
            values = [float(_cell_text(row, index)) for row in used_rows]
            predictor = LogisticPredictor(column_index=index, column=title, coding="numeric")
            prepared.append((predictor, values))
        else:
            levels = sorted({_cell_text(row, index) for row in used_rows})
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
            predictor = LogisticPredictor(
                column_index=index,
                column=title,
                coding="categorical",
                levels=levels,
                reference_level=reference,
            )
            prepared.append((predictor, None))
    return prepared


def _build_design(
    prepared: list[tuple[LogisticPredictor, list[float] | None]],
    used_rows: list[list[str | None]],
) -> tuple[list[np.ndarray], list[_CoefficientMeta]]:
    design_columns: list[np.ndarray] = [np.ones(len(used_rows), dtype=float)]
    coefficient_meta: list[_CoefficientMeta] = [
        _CoefficientMeta("Intercept", None, None, None, None, None)
    ]
    for predictor, numeric_values in prepared:
        if predictor.coding == "numeric":
            assert numeric_values is not None
            design_columns.append(np.asarray(numeric_values, dtype=float))
            coefficient_meta.append(
                _CoefficientMeta(
                    predictor.column,
                    predictor.column_index,
                    predictor.column,
                    "numeric",
                    None,
                    None,
                )
            )
        else:
            reference = predictor.reference_level
            assert reference is not None
            for level in predictor.levels:
                if level == reference:
                    continue
                indicator = [
                    1.0 if _cell_text(row, predictor.column_index) == level else 0.0
                    for row in used_rows
                ]
                design_columns.append(np.asarray(indicator, dtype=float))
                coefficient_meta.append(
                    _CoefficientMeta(
                        f"{predictor.column}: {level} vs {reference}",
                        predictor.column_index,
                        predictor.column,
                        "categorical",
                        level,
                        reference,
                    )
                )
    return design_columns, coefficient_meta


def _unavailable_result(
    data: LogisticRegressionInput,
    params: LogisticRegressionParams,
    note: str,
    *,
    outcome: LogisticOutcome,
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
    if outcome_index not in references:
        raise LogisticRegressionInputError(
            f"Outcome column '{outcome_title}' needs an explicit reference level."
        )
    outcome_reference = references[outcome_index]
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

    prepared = _prepare_predictors(data, used_rows, predictor_indices, references)
    predictors = [predictor for predictor, _values in prepared]

    def unavailable(note: str) -> LogisticRegressionResult:
        return _unavailable_result(
            data,
            params,
            note,
            outcome=outcome,
            predictors=predictors,
            n_rows_used=len(used_rows),
            n_rows_excluded=n_rows_excluded,
            n_events=n_events,
            n_non_events=n_non_events,
        )

    for predictor in predictors:
        if predictor.coding == "categorical" and len(predictor.levels) < 2:
            return unavailable(
                f"Categorical predictor '{predictor.column}' needs at least two levels."
            )

    if n_events == 0 or n_non_events == 0:
        return unavailable("Logistic regression needs both outcome levels in the complete rows.")

    design_columns, coefficient_meta = _build_design(prepared, used_rows)
    parameter_count = len(coefficient_meta)
    if len(used_rows) <= parameter_count:
        return unavailable(
            f"At least {parameter_count + 1} complete rows are required for "
            f"{parameter_count} parameters; found {len(used_rows)}."
        )

    design = np.column_stack(design_columns)
    fit = fit_logistic(design, response)
    if not fit.available:
        return unavailable(fit.note or COMPUTE_NOTE)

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
            return unavailable(COMPUTE_NOTE)
        if not all(
            math.isfinite(value)
            for value in (
                estimate,
                standard_error,
                z_value,
                p_value,
                ci_lower,
                ci_upper,
                odds_ratio,
                or_ci_lower,
                or_ci_upper,
            )
        ):
            return unavailable(COMPUTE_NOTE)
        coefficients.append(
            LogisticCoefficient(
                term=meta.term,
                column_index=meta.column_index,
                column=meta.column,
                coding=meta.coding,
                level=meta.level,
                reference_level=meta.reference_level,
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
        return unavailable(COMPUTE_NOTE)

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
