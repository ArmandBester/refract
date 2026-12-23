"""Random-intercept mixed model for repeated-measures data with missing cells.

Rows are subjects (or matched blocks) and each resolved group is one condition
column. A linear mixed model with a fixed condition effect and a random subject
intercept is fit by maximum likelihood using only the observed cells, so
subjects with partially missing data still contribute their available
observations. The condition effect is tested with a likelihood-ratio test
comparing the full model to an intercept-only random-intercept model, matching
``nlme::lme(..., method = "ML")``.
"""

from __future__ import annotations

import math

import numpy as np
from scipy import optimize, stats

from app.stats.column_data import parse_numeric_column, power_of_two_scale
from app.stats.common import shapiro_wilk
from app.stats.grouping import resolve_grouped_columns
from app.stats.repeated_measures_mixed_model_checks import build_checks
from app.stats.repeated_measures_mixed_model_models import (
    RepeatedMeasuresMixedModelColumn,
    RepeatedMeasuresMixedModelFixedEffect,
    RepeatedMeasuresMixedModelGroupOption,
    RepeatedMeasuresMixedModelGroupSummary,
    RepeatedMeasuresMixedModelInput,
    RepeatedMeasuresMixedModelInputError,
    RepeatedMeasuresMixedModelLikelihoodRatio,
    RepeatedMeasuresMixedModelOmnibus,
    RepeatedMeasuresMixedModelParams,
    RepeatedMeasuresMixedModelResult,
    RepeatedMeasuresMixedModelRows,
    RepeatedMeasuresMixedModelVarianceComponent,
)
from app.stats.repeated_measures_mixed_model_summary import summarize_repeated_measures_mixed_model

__all__ = [
    "RepeatedMeasuresMixedModelColumn",
    "RepeatedMeasuresMixedModelFixedEffect",
    "RepeatedMeasuresMixedModelGroupOption",
    "RepeatedMeasuresMixedModelGroupSummary",
    "RepeatedMeasuresMixedModelInput",
    "RepeatedMeasuresMixedModelInputError",
    "RepeatedMeasuresMixedModelLikelihoodRatio",
    "RepeatedMeasuresMixedModelOmnibus",
    "RepeatedMeasuresMixedModelParams",
    "RepeatedMeasuresMixedModelResult",
    "RepeatedMeasuresMixedModelRows",
    "RepeatedMeasuresMixedModelVarianceComponent",
    "compute_repeated_measures_mixed_model",
]


def _finite_or_none(value: float | None) -> float | None:
    if value is None:
        return None
    return value if math.isfinite(value) else None


def _resolve_groups(
    data: RepeatedMeasuresMixedModelInput,
) -> list[RepeatedMeasuresMixedModelGroupOption]:
    if data.kind != "grouped":
        raise RepeatedMeasuresMixedModelInputError(
            "The mixed model is supported for Grouped tables only."
        )
    resolved = resolve_grouped_columns(data.columns)
    groups: list[RepeatedMeasuresMixedModelGroupOption] = []
    for index, group in enumerate(resolved):
        if len(group.column_indices) != 1:
            raise RepeatedMeasuresMixedModelInputError(
                "The mixed model requires each group to be one column; "
                f"group '{group.title}' contains {len(group.column_indices)} columns."
            )
        groups.append(
            RepeatedMeasuresMixedModelGroupOption(
                group_index=index,
                title=group.title,
                column_index=group.column_indices[0],
            )
        )
    if len(groups) < 2:
        raise RepeatedMeasuresMixedModelInputError(
            "At least two groups are required for the mixed model."
        )
    return groups


def _design_matrix(condition_indices: np.ndarray, num_conditions: int) -> np.ndarray:
    columns = [np.ones(condition_indices.size, dtype=float)]
    for condition in range(1, num_conditions):
        columns.append((condition_indices == condition).astype(float))
    return np.column_stack(columns)


def _fit_model(
    subject_indices: np.ndarray,
    condition_indices: np.ndarray,
    values: np.ndarray,
    num_subjects: int,
    num_conditions: int,
    include_condition: bool,
) -> tuple[bool, float, float, np.ndarray, float]:
    """Return (success, sigma2, tau2, beta, loglik) via profile likelihood."""

    num_fixed = num_conditions if include_condition else 1

    def design_for(subject_condition: np.ndarray) -> np.ndarray:
        if include_condition:
            return _design_matrix(subject_condition, num_conditions)
        return np.ones((subject_condition.size, 1), dtype=float)

    def profile_negative_log_likelihood(log_params: np.ndarray) -> float:
        sigma2 = math.exp(2.0 * float(log_params[0]))
        tau2 = math.exp(2.0 * float(log_params[1]))
        gram = np.zeros((num_fixed, num_fixed), dtype=float)
        rhs = np.zeros(num_fixed, dtype=float)
        log_determinant_sum = 0.0
        total = 0
        quadratic = 0.0
        for subject in range(num_subjects):
            mask = subject_indices == subject
            if not np.any(mask):
                continue
            observed_values = values[mask]
            observed_conditions = condition_indices[mask]
            count = int(observed_values.size)
            covariance = np.eye(count, dtype=float) * sigma2
            covariance = covariance + np.ones((count, count), dtype=float) * tau2
            try:
                inverse = np.linalg.inv(covariance)
            except np.linalg.LinAlgError:
                return 1e10
            design = design_for(observed_conditions)
            gram = gram + design.T @ inverse @ design
            rhs = rhs + design.T @ inverse @ observed_values
            sign, log_determinant = np.linalg.slogdet(covariance)
            if sign <= 0 or not math.isfinite(log_determinant):
                return 1e10
            log_determinant_sum += float(log_determinant)
            total += count
        try:
            beta = np.linalg.solve(gram, rhs)
        except np.linalg.LinAlgError:
            return 1e10
        for subject in range(num_subjects):
            mask = subject_indices == subject
            if not np.any(mask):
                continue
            observed_values = values[mask]
            observed_conditions = condition_indices[mask]
            count = int(observed_values.size)
            covariance = np.eye(count, dtype=float) * sigma2
            covariance = covariance + np.ones((count, count), dtype=float) * tau2
            inverse = np.linalg.inv(covariance)
            design = design_for(observed_conditions)
            residual = observed_values - design @ beta
            quadratic += float(residual @ inverse @ residual)
        log_likelihood = -0.5 * (
            total * math.log(2.0 * math.pi) + log_determinant_sum + quadratic
        )
        if not math.isfinite(log_likelihood):
            return 1e10
        return -log_likelihood

    best_value = math.inf
    best_params = None
    for start in ((0.0, 0.0), (1.0, 1.0), (-1.0, -1.0)):
        try:
            result = optimize.minimize(
                profile_negative_log_likelihood,
                np.asarray(start, dtype=float),
                method="L-BFGS-B",
                options={"maxiter": 100000, "ftol": 1e-15, "gtol": 1e-12, "maxls": 100},
            )
        except Exception:
            continue
        if math.isfinite(result.fun) and result.fun < best_value:
            best_value = float(result.fun)
            best_params = result.x
    if best_params is None:
        try:
            result = optimize.minimize(
                profile_negative_log_likelihood,
                np.asarray((0.0, 0.0), dtype=float),
                method="Nelder-Mead",
                options={"xatol": 1e-12, "fatol": 1e-12, "maxiter": 100000, "maxfev": 100000},
            )
            best_value = float(result.fun)
            best_params = result.x
        except Exception:
            return False, 0.0, 0.0, np.zeros(num_fixed, dtype=float), 0.0

    log_sigma, log_tau = float(best_params[0]), float(best_params[1])
    sigma2 = math.exp(2.0 * log_sigma)
    tau2 = math.exp(2.0 * log_tau)
    # Recompute beta at optimum.
    gram = np.zeros((num_fixed, num_fixed), dtype=float)
    rhs = np.zeros(num_fixed, dtype=float)
    for subject in range(num_subjects):
        mask = subject_indices == subject
        if not np.any(mask):
            continue
        observed_values = values[mask]
        observed_conditions = condition_indices[mask]
        count = int(observed_values.size)
        covariance = np.eye(count, dtype=float) * sigma2
        covariance = covariance + np.ones((count, count), dtype=float) * tau2
        inverse = np.linalg.inv(covariance)
        design = design_for(observed_conditions)
        gram = gram + design.T @ inverse @ design
        rhs = rhs + design.T @ inverse @ observed_values
    beta = np.linalg.solve(gram, rhs)
    log_likelihood = -best_value
    return True, sigma2, tau2, beta, log_likelihood



def compute_repeated_measures_mixed_model(
    data: RepeatedMeasuresMixedModelInput, params: RepeatedMeasuresMixedModelParams
) -> RepeatedMeasuresMixedModelResult:
    """Fit a random-intercept mixed model to repeated-measures data."""
    groups = _resolve_groups(data)
    num_conditions = len(groups)
    parsed = [parse_numeric_column(data.rows, group.column_index) for group in groups]

    all_values = [value for group in parsed for value in group.values]
    max_absolute = max([abs(value) for value in all_values] + [0.0])
    scale = power_of_two_scale(max_absolute)

    scaled_values_by_group = [np.asarray(group.values, dtype=float) / scale for group in parsed]

    group_summaries: list[RepeatedMeasuresMixedModelGroupSummary] = []
    for group, parsed_group, scaled in zip(groups, parsed, scaled_values_by_group, strict=True):
        n = int(scaled.size)
        mean = float(np.mean(scaled)) * scale if n >= 1 else None
        sd = float(np.std(scaled, ddof=1)) * scale if n >= 2 else None
        median = float(np.median(scaled)) * scale if n >= 1 else None
        notes: list[str] = []
        if parsed_group.non_numeric:
            notes.append(
                f"{parsed_group.non_numeric} non-numeric or non-finite cell(s) were ignored."
            )
        group_summaries.append(
            RepeatedMeasuresMixedModelGroupSummary(
                group_index=group.group_index,
                title=group.title,
                column_index=group.column_index,
                n=n,
                missing=parsed_group.missing,
                non_numeric=parsed_group.non_numeric,
                mean=_finite_or_none(mean),
                sd=_finite_or_none(sd),
                median=_finite_or_none(median),
                normality=shapiro_wilk(scaled),
                notes=notes,
            )
        )

    # Build observed-cell arrays.
    subject_indices_list: list[int] = []
    condition_indices_list: list[int] = []
    values_list: list[float] = []
    missing_cells = 0
    non_numeric_cells = 0
    for row_index in range(len(data.rows)):
        row = data.rows[row_index]
        for condition_index, group in enumerate(groups):
            raw = row[group.column_index] if group.column_index < len(row) else None
            if raw is None or raw.strip() == "":
                missing_cells += 1
                continue
            try:
                value = float(raw.strip())
            except ValueError:
                non_numeric_cells += 1
                continue
            if not math.isfinite(value):
                non_numeric_cells += 1
                continue
            subject_indices_list.append(row_index)
            condition_indices_list.append(condition_index)
            values_list.append(value / scale)

    observed_subject_ids = sorted(set(subject_indices_list))
    subject_id_map = {subject_id: index for index, subject_id in enumerate(observed_subject_ids)}
    subject_indices = np.asarray(
        [subject_id_map[value] for value in subject_indices_list], dtype=int
    )
    condition_indices = np.asarray(condition_indices_list, dtype=int)
    values = np.asarray(values_list, dtype=float)
    num_subjects = len(observed_subject_ids)
    observations = int(values.size)

    # Fit full and null models.
    full_success, full_sigma2, full_tau2, full_beta, full_loglik = _fit_model(
        subject_indices, condition_indices, values, num_subjects, num_conditions, True
    )
    null_success, null_sigma2, null_tau2, null_beta, null_loglik = _fit_model(
        subject_indices, condition_indices, values, num_subjects, num_conditions, False
    )

    scale_squared = scale * scale
    subject_variance = _finite_or_none(full_tau2 * scale_squared) if full_success else None
    residual_variance = _finite_or_none(full_sigma2 * scale_squared) if full_success else None
    subject_sd = (
        _finite_or_none(math.sqrt(full_tau2) * scale) if full_success and full_tau2 >= 0 else None
    )
    residual_sd = (
        _finite_or_none(math.sqrt(full_sigma2) * scale)
        if full_success and full_sigma2 >= 0
        else None
    )

    variance_components = [
        RepeatedMeasuresMixedModelVarianceComponent(
            source="Subjects (random intercept)",
            variance=subject_variance,
            sd=subject_sd,
        ),
        RepeatedMeasuresMixedModelVarianceComponent(
            source="Residual",
            variance=residual_variance,
            sd=residual_sd,
        ),
    ]
    random_effects = [variance_components[0]]

    fixed_effects: list[RepeatedMeasuresMixedModelFixedEffect] = []
    term_names = ["Intercept"] + [f"Condition {groups[i].title}" for i in range(1, num_conditions)]
    if full_success:
        for index, term in enumerate(term_names):
            estimate = (
                _finite_or_none(float(full_beta[index] * scale)) if index < full_beta.size else None
            )
            fixed_effects.append(
                RepeatedMeasuresMixedModelFixedEffect(
                    term=term,
                    estimate=estimate,
                )
            )

    # Likelihood-ratio test.
    lrt_available = bool(
        full_success and null_success and math.isfinite(full_loglik) and math.isfinite(null_loglik)
    )
    lrt_statistic: float | None = None
    lrt_p: float | None = None
    if lrt_available:
        lrt_statistic = 2.0 * (full_loglik - null_loglik)
        if not math.isfinite(lrt_statistic) or lrt_statistic < 0.0:
            lrt_statistic = 0.0 if (not math.isfinite(lrt_statistic)) else lrt_statistic
        lrt_p = _finite_or_none(float(stats.chi2.sf(lrt_statistic, num_conditions - 1)))
    lrt_note = None if lrt_available else "The mixed model could not be fit."

    omnibus_available = lrt_available
    omnibus_statistic = lrt_statistic
    omnibus_p = lrt_p
    omnibus_note = lrt_note

    aic: float | None = None
    bic: float | None = None
    if full_success and math.isfinite(full_loglik):
        # Full model params: 2 variance + num_conditions fixed effects.
        num_params = 2 + num_conditions
        aic = _finite_or_none(-2.0 * full_loglik + 2.0 * num_params)
        bic = _finite_or_none(-2.0 * full_loglik + math.log(max(observations, 1)) * num_params)

    result = RepeatedMeasuresMixedModelResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        groups=groups,
        rows=RepeatedMeasuresMixedModelRows(
            total_rows=len(data.rows),
            subjects=num_subjects,
            conditions=num_conditions,
            observations=observations,
            missing_cells=missing_cells,
            non_numeric_cells=non_numeric_cells,
        ),
        group_summaries=group_summaries,
        fixed_effects=fixed_effects,
        variance_components=variance_components,
        residual_variance=residual_variance,
        residual_sd=residual_sd,
        subject_variance=subject_variance,
        subject_sd=subject_sd,
        random_effects=random_effects,
        omnibus=RepeatedMeasuresMixedModelOmnibus(
            available=omnibus_available,
            statistic=_finite_or_none(omnibus_statistic),
            df=num_conditions - 1 if omnibus_available else None,
            p_value=omnibus_p,
            subjects=num_subjects,
            num_groups=num_conditions,
            observations=observations,
            note=omnibus_note,
        ),
        likelihood_ratio=RepeatedMeasuresMixedModelLikelihoodRatio(
            available=lrt_available,
            statistic=_finite_or_none(lrt_statistic),
            df=num_conditions - 1 if lrt_available else None,
            p_value=lrt_p,
            log_likelihood_null=_finite_or_none(null_loglik) if null_success else None,
            log_likelihood_full=_finite_or_none(full_loglik) if full_success else None,
            note=lrt_note,
        ),
        log_likelihood_null=_finite_or_none(null_loglik) if null_success else None,
        log_likelihood_full=_finite_or_none(full_loglik) if full_success else None,
        aic=aic,
        bic=bic,
        checks=[],
        summary="",
    )
    result.checks = build_checks(result)
    result.summary = summarize_repeated_measures_mixed_model(result)
    return result
