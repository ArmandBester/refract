"""Cox proportional-hazards regression on Survival tables."""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from app.stats.cox_checks import build_cox_checks
from app.stats.cox_fit import CoxFitError, fit_cox, ph_test
from app.stats.cox_models import (
    CoxCoefficient,
    CoxColumn,
    CoxInput,
    CoxInputError,
    CoxOverall,
    CoxParams,
    CoxPhTerm,
    CoxPhTestResult,
    CoxPredictor,
    CoxResult,
)
from app.stats.cox_summary import build_cox_summary


def _cell_text(row: list[str | None], index: int) -> str:
    value = row[index] if index < len(row) else None
    return "" if value is None else value.strip()


def _parse_time(text: str, row_index: int) -> float:
    try:
        value = float(text)
    except ValueError as exc:
        raise CoxInputError(f"Time in row {row_index + 1} must be a non-negative number.") from exc
    if not math.isfinite(value) or value < 0.0:
        raise CoxInputError(f"Time in row {row_index + 1} must be a non-negative number.")
    return value


def _parse_event(text: str, row_index: int) -> int:
    if text not in {"0", "1"}:
        raise CoxInputError(f"Event in row {row_index + 1} must be 0 (censored) or 1 (event).")
    return int(text)


def _predictor_columns(columns: list[CoxColumn]) -> list[tuple[int, str, str]]:
    if len(columns) < 2:
        raise CoxInputError(
            "Survival tables need the first column as time and the second column as event."
        )
    roles = [column.role for column in columns]
    if roles[0] != "time" or roles[1] != "event":
        raise CoxInputError(
            "Survival tables need the first column as time and the second column as event."
        )
    group_seen = False
    predictors: list[tuple[int, str, str]] = []
    for index in range(2, len(columns)):
        role = roles[index]
        if role == "group":
            if group_seen:
                raise CoxInputError(
                    "Survival tables allow at most one group column after the event column."
                )
            group_seen = True
        elif role != "covariate":
            raise CoxInputError(
                "Survival tables need the first column as time, the second as event, "
                "and only group or covariate columns after the event column."
            )
        predictors.append((index, role, columns[index].title))
    return predictors


def _is_numeric_values(values: list[str]) -> bool:
    if not values:
        return True
    try:
        numbers = [float(value) for value in values]
    except ValueError:
        return False
    return all(math.isfinite(value) for value in numbers)


def _unavailable(
    data: CoxInput,
    params: CoxParams,
    note: str,
    *,
    predictors: list[CoxPredictor],
    n_subjects: int,
    n_events: int,
    n_excluded: int,
    notes: list[str],
    ph_note: str = "The proportional-hazards test needs a fitted Cox model.",
) -> CoxResult:
    result = CoxResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        available=False,
        note=note,
        n_subjects=n_subjects,
        n_events=n_events,
        n_excluded=n_excluded,
        predictors=predictors,
        ph_test=CoxPhTestResult(available=False, note=ph_note),
        notes=notes,
    )
    result.checks = build_cox_checks(result)
    result.summary = build_cox_summary(result)
    return result


def compute_cox(data: CoxInput, params: CoxParams) -> CoxResult:
    """Fit Cox regression and run the proportional-hazards score test."""
    if data.kind != "survival":
        raise CoxInputError("Cox regression is supported for Survival tables.")
    predictor_columns = _predictor_columns(data.columns)

    base_rows: list[tuple[float, int, list[str | None]]] = []
    missing_time_event = 0
    zero_time = 0
    for row_index, source_row in enumerate(data.rows):
        time_text = _cell_text(source_row, 0)
        event_text = _cell_text(source_row, 1)
        if time_text == "" or event_text == "":
            missing_time_event += 1
            continue
        time = _parse_time(time_text, row_index)
        event = _parse_event(event_text, row_index)
        if time == 0.0:
            zero_time += 1
            continue
        row_values: list[str | None] = []
        for column_index, role, _title in predictor_columns:
            text = _cell_text(source_row, column_index)
            if role == "group":
                row_values.append(text or "All")
            else:
                row_values.append(text if text != "" else None)
        base_rows.append((time, event, row_values))

    used_rows: list[tuple[float, int, list[str | None]]] = []
    missing_covariate = 0
    for base_row in base_rows:
        base_values = base_row[2]
        if any(
            role == "covariate" and base_values[position] is None
            for position, (_index, role, _title) in enumerate(predictor_columns)
        ):
            missing_covariate += 1
            continue
        used_rows.append(base_row)

    notes: list[str] = []
    if zero_time > 0:
        notes.append(f"{zero_time} row(s) with time 0 were excluded from the Cox model.")
    if missing_time_event > 0:
        notes.append(f"{missing_time_event} row(s) with a missing time or event were ignored.")
    if missing_covariate > 0:
        notes.append(
            f"{missing_covariate} row(s) with a missing covariate value were excluded "
            "from the Cox model."
        )

    total_rows = len(data.rows)
    predictors: list[CoxPredictor] = []
    for position, (_index, role, title) in enumerate(predictor_columns):
        predictor_values = [str(used_row[2][position]) for used_row in used_rows]
        if role == "group" or not _is_numeric_values(predictor_values):
            levels = list(dict.fromkeys(predictor_values))
            predictors.append(
                CoxPredictor(
                    column=title,
                    role=role,  # type: ignore[arg-type]
                    coding="categorical",
                    levels=levels,
                    reference_level=levels[0] if levels else None,
                )
            )
        else:
            predictors.append(
                CoxPredictor(column=title, role=role, coding="numeric")  # type: ignore[arg-type]
            )

    n_subjects = len(used_rows)
    n_events = sum(used_row[1] for used_row in used_rows)
    n_excluded = total_rows - n_subjects
    if not predictor_columns:
        return _unavailable(
            data,
            params,
            "Cox regression needs at least one group or covariate column.",
            predictors=[],
            n_subjects=len(base_rows),
            n_events=sum(base_row[1] for base_row in base_rows),
            n_excluded=total_rows - len(base_rows),
            notes=notes,
        )
    if n_events == 0:
        return _unavailable(
            data,
            params,
            "Cox regression needs at least one event.",
            predictors=predictors,
            n_subjects=n_subjects,
            n_events=0,
            n_excluded=n_excluded,
            notes=notes,
        )
    for predictor in predictors:
        if predictor.coding == "categorical" and len(predictor.levels) < 2:
            return _unavailable(
                data,
                params,
                "Cox regression needs each categorical predictor to have at least two levels.",
                predictors=predictors,
                n_subjects=n_subjects,
                n_events=n_events,
                n_excluded=n_excluded,
                notes=notes,
            )

    design_columns: list[np.ndarray] = []
    coefficient_info: list[tuple[str, str, str, str | None, str | None]] = []
    term_slices: list[list[int]] = []
    term_names: list[str] = []
    cursor = 0
    for position, predictor in enumerate(predictors):
        start = cursor
        column_values = [str(used_row[2][position]) for used_row in used_rows]
        if predictor.coding == "numeric":
            design_columns.append(
                np.asarray([float(value) for value in column_values], dtype=float)
            )
            coefficient_info.append(
                (predictor.column, predictor.column, predictor.role, None, None)
            )
            cursor += 1
        else:
            assert predictor.reference_level is not None
            for level in predictor.levels[1:]:
                design_columns.append(
                    np.asarray(
                        [1.0 if value == level else 0.0 for value in column_values],
                        dtype=float,
                    )
                )
                label = f"{predictor.column}: {level} vs {predictor.reference_level}"
                coefficient_info.append(
                    (
                        label,
                        predictor.column,
                        predictor.role,
                        level,
                        predictor.reference_level,
                    )
                )
                cursor += 1
        term_slices.append(list(range(start, cursor)))
        term_names.append(predictor.column)

    design = np.column_stack(design_columns)
    design = design - design.mean(axis=0)
    time_array = np.asarray([used_row[0] for used_row in used_rows], dtype=float)
    event_array = np.asarray([used_row[1] for used_row in used_rows], dtype=int)

    try:
        fit = fit_cox(design, time_array, event_array, params.ties)
    except CoxFitError:
        return _unavailable(
            data,
            params,
            "Cox regression could not be computed for these data.",
            predictors=predictors,
            n_subjects=n_subjects,
            n_events=n_events,
            n_excluded=n_excluded,
            notes=notes,
        )

    z_critical = float(stats.norm.ppf(1.0 - (1.0 - params.confidence_level) / 2.0))
    coefficients: list[CoxCoefficient] = []
    for index, (term, column, coef_role, coef_level, coef_reference) in enumerate(coefficient_info):
        beta = float(fit.beta[index])
        standard_error = float(fit.standard_error[index])
        z_value = beta / standard_error
        p_value = float(2.0 * stats.norm.sf(abs(z_value)))
        try:
            hazard_ratio = float(math.exp(beta))
            ci_lower = float(math.exp(beta - z_critical * standard_error))
            ci_upper = float(math.exp(beta + z_critical * standard_error))
        except OverflowError:
            return _unavailable(
                data,
                params,
                "Cox regression could not be computed for these data.",
                predictors=predictors,
                n_subjects=n_subjects,
                n_events=n_events,
                n_excluded=n_excluded,
                notes=notes,
            )
        if not all(
            math.isfinite(value)
            for value in (beta, standard_error, z_value, p_value, hazard_ratio, ci_lower, ci_upper)
        ):
            return _unavailable(
                data,
                params,
                "Cox regression could not be computed for these data.",
                predictors=predictors,
                n_subjects=n_subjects,
                n_events=n_events,
                n_excluded=n_excluded,
                notes=notes,
            )
        coefficients.append(
            CoxCoefficient(
                term=term,
                column=column,
                role=coef_role,  # type: ignore[arg-type]
                level=coef_level,
                reference_level=coef_reference,
                coefficient=beta,
                standard_error=standard_error,
                z=z_value,
                p_value=p_value,
                hazard_ratio=hazard_ratio,
                ci_lower=ci_lower,
                ci_upper=ci_upper,
            )
        )

    log_likelihood = fit.log_likelihood
    null_log_likelihood = fit.null_log_likelihood
    degrees = len(coefficients)
    lr_statistic = 2.0 * (log_likelihood - null_log_likelihood)
    lr_p = float(stats.chi2.sf(lr_statistic, degrees))
    if not all(
        math.isfinite(value) for value in (log_likelihood, null_log_likelihood, lr_statistic, lr_p)
    ):
        return _unavailable(
            data,
            params,
            "Cox regression could not be computed for these data.",
            predictors=predictors,
            n_subjects=n_subjects,
            n_events=n_events,
            n_excluded=n_excluded,
            notes=notes,
        )

    try:
        ph_terms, global_stat, global_df, global_p = ph_test(
            design,
            time_array,
            event_array,
            fit.beta,
            params.ties,
            term_slices,
            term_names,
        )
        ph_result = CoxPhTestResult(
            available=True,
            terms=[
                CoxPhTerm(term=name, statistic=statistic, df=df, p_value=p_value)
                for name, statistic, df, p_value in ph_terms
            ],
            global_statistic=global_stat,
            global_df=global_df,
            global_p_value=global_p,
        )
    except CoxFitError:
        ph_result = CoxPhTestResult(
            available=False,
            note="The proportional-hazards test could not be computed for these data.",
        )

    result = CoxResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        available=True,
        n_subjects=n_subjects,
        n_events=n_events,
        n_excluded=n_excluded,
        predictors=predictors,
        coefficients=coefficients,
        log_likelihood=log_likelihood,
        null_log_likelihood=null_log_likelihood,
        aic=-2.0 * log_likelihood + 2.0 * degrees,
        overall=CoxOverall(statistic=lr_statistic, df=degrees, p_value=lr_p),
        ph_test=ph_result,
        notes=notes,
    )
    result.checks = build_cox_checks(result)
    result.summary = build_cox_summary(result)
    return result


__all__ = [
    "CoxColumn",
    "CoxInput",
    "CoxInputError",
    "CoxParams",
    "CoxResult",
    "compute_cox",
]
