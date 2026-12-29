"""Poisson regression on Multiple variables tables."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

import numpy as np
from scipy import stats

from app.stats.column_data import cell_at, classify_cell
from app.stats.poisson_regression_checks import build_poisson_checks
from app.stats.poisson_regression_fit import COMPUTE_NOTE, fit_poisson
from app.stats.poisson_regression_models import (
    PoissonCoefficient,
    PoissonOutcome,
    PoissonOverall,
    PoissonPredictor,
    PoissonRegressionInput,
    PoissonRegressionInputError,
    PoissonRegressionParams,
    PoissonRegressionResult,
)
from app.stats.poisson_regression_summary import build_poisson_summary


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


def _reference_map(params: PoissonRegressionParams) -> dict[int, str]:
    references: dict[int, str] = {}
    for entry in params.reference_levels:
        level = entry.level.strip()
        if not level:
            raise PoissonRegressionInputError("Reference levels cannot be blank.")
        if entry.column_index in references:
            raise PoissonRegressionInputError(
                f"Column index {entry.column_index} has more than one reference level."
            )
        references[entry.column_index] = level
    return references


def _validate_selection(
    data: PoissonRegressionInput, params: PoissonRegressionParams
) -> tuple[int, list[int]]:
    if data.kind != "multiple_variables":
        raise PoissonRegressionInputError(
            "Poisson regression is supported for Multiple variables tables."
        )
    if not data.columns:
        raise PoissonRegressionInputError("The table has no columns.")
    if any(column.role != "value" for column in data.columns):
        raise PoissonRegressionInputError("Multiple variables tables only allow value columns.")
    column_count = len(data.columns)
    outcome_index = params.outcome_column
    if outcome_index < 0 or outcome_index >= column_count:
        raise PoissonRegressionInputError(
            f"Outcome column index {outcome_index} is outside the table."
        )
    predictor_indices = params.predictor_columns
    if len(set(predictor_indices)) != len(predictor_indices):
        raise PoissonRegressionInputError("Predictor columns cannot repeat.")
    for index in predictor_indices:
        if index < 0 or index >= column_count:
            raise PoissonRegressionInputError(
                f"Predictor column index {index} is outside the table."
            )
        if index == outcome_index:
            raise PoissonRegressionInputError(
                "The outcome column cannot also be a predictor column."
            )
    return outcome_index, predictor_indices


def _is_numeric_column(used_rows: list[list[str | None]], index: int) -> bool:
    kinds = [classify_cell(cell_at(row, index))[0] for row in used_rows]
    return all(kind == "value" for kind in kinds)


def _prepare_predictors(
    data: PoissonRegressionInput,
    used_rows: list[list[str | None]],
    predictor_indices: list[int],
    references: dict[int, str],
) -> list[tuple[PoissonPredictor, list[float] | None]]:
    prepared: list[tuple[PoissonPredictor, list[float] | None]] = []
    for index in predictor_indices:
        title = data.columns[index].title
        if _is_numeric_column(used_rows, index):
            if index in references:
                raise PoissonRegressionInputError(
                    f"Column '{title}' is numeric; do not choose a reference level."
                )
            values = [float(_cell_text(row, index)) for row in used_rows]
            predictor = PoissonPredictor(column_index=index, column=title, coding="numeric")
            prepared.append((predictor, values))
        else:
            levels = sorted({_cell_text(row, index) for row in used_rows})
            if index not in references:
                raise PoissonRegressionInputError(
                    f"Categorical predictor '{title}' needs an explicit reference level."
                )
            reference = references[index]
            if reference not in levels:
                raise PoissonRegressionInputError(
                    f"Reference level '{reference}' for predictor '{title}' is not in the "
                    f"data levels: {', '.join(levels)}."
                )
            predictor = PoissonPredictor(
                column_index=index,
                column=title,
                coding="categorical",
                levels=levels,
                reference_level=reference,
            )
            prepared.append((predictor, None))
    return prepared


def _build_design(
    prepared: list[tuple[PoissonPredictor, list[float] | None]],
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
    data: PoissonRegressionInput,
    params: PoissonRegressionParams,
    note: str,
    *,
    outcome: PoissonOutcome,
    predictors: list[PoissonPredictor],
    n_rows_used: int,
    n_rows_excluded: int,
    total_count: float,
    zero_count: int,
) -> PoissonRegressionResult:
    result = PoissonRegressionResult(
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
        total_count=total_count,
        zero_count=zero_count,
    )
    result.checks = build_poisson_checks(result)
    result.summary = build_poisson_summary(result)
    return result


def compute_poisson_regression(
    data: PoissonRegressionInput, params: PoissonRegressionParams
) -> PoissonRegressionResult:
    """Fit Poisson regression with a log link and explicit categorical references."""
    outcome_index, predictor_indices = _validate_selection(data, params)
    references = _reference_map(params)
    selected_indices = [outcome_index, *predictor_indices]
    for column_index in references:
        if column_index == outcome_index:
            raise PoissonRegressionInputError("The outcome column cannot have a reference level.")
        if column_index not in predictor_indices:
            raise PoissonRegressionInputError(
                f"Reference level given for unused column index {column_index}."
            )

    used_rows = [
        row for row in data.rows if all(_cell_text(row, index) != "" for index in selected_indices)
    ]
    n_rows_excluded = len(data.rows) - len(used_rows)
    if not used_rows:
        raise PoissonRegressionInputError(
            "No rows have complete values for the outcome and predictor columns."
        )

    outcome_title = data.columns[outcome_index].title
    outcome_values: list[float] = []
    for row in used_rows:
        text = _cell_text(row, outcome_index)
        kind, number = classify_cell(text)
        if kind != "value" or number is None or not math.isfinite(number):
            raise PoissonRegressionInputError(
                f"Outcome column '{outcome_title}' must contain non-negative finite numbers."
            )
        if number < 0.0:
            raise PoissonRegressionInputError(
                f"Outcome column '{outcome_title}' must contain non-negative numbers."
            )
        outcome_values.append(float(number))

    outcome = PoissonOutcome(
        column_index=outcome_index,
        column=outcome_title,
        min_count=min(outcome_values),
        max_count=max(outcome_values),
    )
    response = np.asarray(outcome_values, dtype=float)
    total_count = float(np.sum(response))
    zero_count = int(np.sum(response == 0.0))

    prepared = _prepare_predictors(data, used_rows, predictor_indices, references)
    predictors = [predictor for predictor, _values in prepared]

    def unavailable(note: str) -> PoissonRegressionResult:
        return _unavailable_result(
            data,
            params,
            note,
            outcome=outcome,
            predictors=predictors,
            n_rows_used=len(used_rows),
            n_rows_excluded=n_rows_excluded,
            total_count=total_count,
            zero_count=zero_count,
        )

    for predictor in predictors:
        if predictor.coding == "categorical" and len(predictor.levels) < 2:
            return unavailable(
                f"Categorical predictor '{predictor.column}' needs at least two levels."
            )

    if total_count == 0.0:
        return unavailable("Poisson regression needs a positive outcome total.")

    design_columns, coefficient_meta = _build_design(prepared, used_rows)
    parameter_count = len(coefficient_meta)
    if len(used_rows) <= parameter_count:
        return unavailable(
            f"At least {parameter_count + 1} complete rows are required for "
            f"{parameter_count} parameters; found {len(used_rows)}."
        )

    design = np.column_stack(design_columns)
    fit = fit_poisson(design, response)
    if not fit.available:
        return unavailable(fit.note or COMPUTE_NOTE)

    z_critical = float(stats.norm.ppf(1.0 - (1.0 - params.confidence_level) / 2.0))
    coefficients: list[PoissonCoefficient] = []
    for meta, estimate, standard_error in zip(
        coefficient_meta, fit.estimates, fit.standard_errors, strict=True
    ):
        z_value = estimate / standard_error
        p_value = float(2.0 * stats.norm.sf(abs(z_value)))
        ci_lower = estimate - z_critical * standard_error
        ci_upper = estimate + z_critical * standard_error
        try:
            rate_ratio = math.exp(estimate)
            rr_ci_lower = math.exp(ci_lower)
            rr_ci_upper = math.exp(ci_upper)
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
                rate_ratio,
                rr_ci_lower,
                rr_ci_upper,
            )
        ):
            return unavailable(COMPUTE_NOTE)
        coefficients.append(
            PoissonCoefficient(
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
                rate_ratio=rate_ratio,
                rr_ci_lower=rr_ci_lower,
                rr_ci_upper=rr_ci_upper,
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

    result = PoissonRegressionResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        outcome=outcome,
        predictors=predictors,
        available=True,
        n_rows_used=len(used_rows),
        n_rows_excluded=n_rows_excluded,
        total_count=total_count,
        zero_count=zero_count,
        residual_degrees_of_freedom=len(used_rows) - parameter_count,
        coefficients=coefficients,
        log_likelihood=log_likelihood,
        null_log_likelihood=null_log_likelihood,
        null_deviance=fit.null_deviance,
        residual_deviance=fit.residual_deviance,
        aic=-2.0 * log_likelihood + 2.0 * parameter_count,
        mcfadden_r2=1.0 - log_likelihood / null_log_likelihood,
        overall=PoissonOverall(statistic=llr_statistic, df=degrees, p_value=llr_p_value),
    )
    result.checks = build_poisson_checks(result)
    result.summary = build_poisson_summary(result)
    return result


__all__ = [
    "PoissonRegressionParams",
    "PoissonRegressionInput",
    "PoissonRegressionInputError",
    "PoissonRegressionResult",
    "compute_poisson_regression",
]
