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
from app.stats.common import bartlett_homogeneity, shapiro_wilk
from app.stats.grouping import resolve_grouped_columns
from app.stats.repeated_measures_mixed_model_checks import build_checks
from app.stats.repeated_measures_mixed_model_models import (
    RepeatedMeasuresMixedModelColumn,
    RepeatedMeasuresMixedModelContrast,
    RepeatedMeasuresMixedModelFixedEffect,
    RepeatedMeasuresMixedModelGroupOption,
    RepeatedMeasuresMixedModelGroupSummary,
    RepeatedMeasuresMixedModelInfluence,
    RepeatedMeasuresMixedModelInput,
    RepeatedMeasuresMixedModelInputError,
    RepeatedMeasuresMixedModelLikelihoodRatio,
    RepeatedMeasuresMixedModelMissingnessPattern,
    RepeatedMeasuresMixedModelOmnibus,
    RepeatedMeasuresMixedModelParams,
    RepeatedMeasuresMixedModelResidual,
    RepeatedMeasuresMixedModelResult,
    RepeatedMeasuresMixedModelRows,
    RepeatedMeasuresMixedModelSubjectEffect,
    RepeatedMeasuresMixedModelVarianceComponent,
)
from app.stats.repeated_measures_mixed_model_summary import summarize_repeated_measures_mixed_model
from app.stats.stable_linear_algebra import svd_inverse, svd_solve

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
    "RepeatedMeasuresMixedModelSubjectEffect",
    "RepeatedMeasuresMixedModelVarianceComponent",
    "compute_repeated_measures_mixed_model",
]


def _finite_or_none(value: float | None) -> float | None:
    if value is None:
        return None
    return value if math.isfinite(value) else None


def _adjust_p_values(p_values: list[float], method: str) -> list[float]:
    if method == "bonferroni":
        count = len(p_values)
        return [min(1.0, p * count) for p in p_values]
    # Holm step-down.
    order = sorted(range(len(p_values)), key=lambda index: p_values[index])
    adjusted = [0.0] * len(p_values)
    running = 0.0
    for rank, index in enumerate(order):
        value = p_values[index] * (len(p_values) - rank)
        running = max(running, value)
        adjusted[index] = min(1.0, running)
    return adjusted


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


def _fixed_effect_transform(num_conditions: int) -> np.ndarray:
    """Map each condition to its fixed-effect row (intercept + condition effect)."""
    transform = np.zeros((num_conditions, num_conditions), dtype=float)
    transform[0, 0] = 1.0
    for condition in range(1, num_conditions):
        transform[condition, 0] = 1.0
        transform[condition, condition] = 1.0
    return transform


def _fit_model(
    subject_indices: np.ndarray,
    condition_indices: np.ndarray,
    values: np.ndarray,
    num_subjects: int,
    num_conditions: int,
    include_condition: bool,
) -> tuple[bool, float, float, np.ndarray, np.ndarray, float]:
    """Return (success, sigma2, tau2, beta, loglik) via profile likelihood."""

    num_fixed = num_conditions if include_condition else 1

    def design_for(subject_condition: np.ndarray) -> np.ndarray:
        if include_condition:
            return _design_matrix(subject_condition, num_conditions)
        return np.ones((subject_condition.size, 1), dtype=float)

    # Precompute per-subject blocks once.
    blocks: list[tuple[int, np.ndarray, np.ndarray]] = []
    for subject in range(num_subjects):
        mask = subject_indices == subject
        if not np.any(mask):
            continue
        blocks.append((subject, values[mask], condition_indices[mask]))

    def unavailable() -> tuple[bool, float, float, np.ndarray, np.ndarray, float]:
        return (
            False,
            0.0,
            0.0,
            np.zeros(num_fixed, dtype=float),
            np.zeros((num_fixed, num_fixed), dtype=float),
            0.0,
        )

    penalty = 1e10

    value_sum_squares = sum(
        float(observed_values @ observed_values)
        for _subject, observed_values, _conditions in blocks
    )
    # Residuals below rounding error mean an exact fit at the variance boundary.
    exact_fit_tolerance = value_sum_squares * float(np.finfo(float).eps) ** 2

    def fit_at(
        log_params: np.ndarray,
    ) -> tuple[float, float, np.ndarray, np.ndarray, float, np.ndarray] | None:
        try:
            with np.errstate(over="raise", invalid="raise", divide="raise"):
                sigma2 = math.exp(2.0 * float(log_params[0]))
                tau2 = math.exp(2.0 * float(log_params[1]))
                if not (
                    math.isfinite(sigma2) and math.isfinite(tau2) and sigma2 > 0.0 and tau2 > 0.0
                ):
                    return None
                gram = np.zeros((num_fixed, num_fixed), dtype=float)
                rhs = np.zeros(num_fixed, dtype=float)
                inverses: list[np.ndarray] = []
                log_determinant_sum = 0.0
                total = 0
                for _subject, observed_values, observed_conditions in blocks:
                    count = int(observed_values.size)
                    covariance = sigma2 * np.eye(count, dtype=float)
                    covariance = covariance + tau2 * np.ones((count, count), dtype=float)
                    inverse = svd_inverse(covariance)
                    if inverse is None:
                        return None
                    inverses.append(inverse)
                    design = design_for(observed_conditions)
                    gram = gram + design.T @ inverse @ design
                    rhs = rhs + design.T @ inverse @ observed_values
                    sign, log_determinant = np.linalg.slogdet(covariance)
                    if sign <= 0:
                        return None
                    log_determinant_sum += float(log_determinant)
                    total += count
                beta = svd_solve(gram, rhs)
                if beta is None:
                    return None
                quadratic = 0.0
                raw_residual_sum_squares = 0.0
                gradient_sigma = 0.0
                gradient_tau = 0.0
                for (_subject, observed_values, observed_conditions), inverse in zip(
                    blocks, inverses, strict=True
                ):
                    residual = observed_values - design_for(observed_conditions) @ beta
                    weighted_residual = inverse @ residual
                    count = int(observed_values.size)
                    denominator = sigma2 + count * tau2
                    quadratic += float(residual @ weighted_residual)
                    raw_residual_sum_squares += float(residual @ residual)
                    trace = (count - 1) / sigma2 + 1.0 / denominator
                    gradient_sigma += 0.5 * (trace - float(weighted_residual @ weighted_residual))
                    total_weighted = float(np.sum(weighted_residual))
                    gradient_tau += 0.5 * (count / denominator - total_weighted * total_weighted)
                if quadratic <= 0.0 or raw_residual_sum_squares <= exact_fit_tolerance:
                    return None
                log_likelihood = -0.5 * (
                    total * math.log(2.0 * math.pi) + log_determinant_sum + quadratic
                )
                if not math.isfinite(log_likelihood):
                    return None
                cov_beta = svd_inverse(gram)
                if cov_beta is None:
                    return None
                gradient = np.asarray(
                    [2.0 * sigma2 * gradient_sigma, 2.0 * tau2 * gradient_tau], dtype=float
                )
                if not np.all(np.isfinite(gradient)):
                    return None
                return sigma2, tau2, beta, cov_beta, -log_likelihood, gradient
        except (FloatingPointError, OverflowError, ValueError, np.linalg.LinAlgError):
            return None

    def profile_negative_log_likelihood(log_params: np.ndarray) -> float:
        terms = fit_at(log_params)
        if terms is None:
            return penalty
        return terms[4]

    def profile_objective(log_params: np.ndarray) -> tuple[float, np.ndarray]:
        terms = fit_at(log_params)
        if terms is None:
            return penalty, np.zeros(2, dtype=float)
        return terms[4], terms[5]

    best_value = math.inf
    best_params = None
    for start in ((0.0, 0.0), (1.0, 1.0), (-1.0, -1.0)):
        try:
            result = optimize.minimize(
                profile_objective,
                np.asarray(start, dtype=float),
                method="L-BFGS-B",
                jac=True,
                options={"maxiter": 100000, "ftol": 1e-15, "gtol": 1e-12, "maxls": 100},
            )
        except Exception:
            continue
        if math.isfinite(result.fun) and result.fun < penalty and result.fun < best_value:
            best_value = float(result.fun)
            best_params = result.x
    if best_params is None:
        try:
            fallback = optimize.minimize(
                profile_negative_log_likelihood,
                np.asarray((0.0, 0.0), dtype=float),
                method="Nelder-Mead",
                options={"xatol": 1e-12, "fatol": 1e-12, "maxiter": 100000, "maxfev": 100000},
            )
        except Exception:
            fallback = None
        if fallback is not None and math.isfinite(fallback.fun) and fallback.fun < penalty:
            best_params = fallback.x
    if best_params is None:
        return unavailable()
    terms = fit_at(best_params)
    if terms is None:
        return unavailable()
    sigma2, tau2, beta, cov_beta, negative_log_likelihood, _gradient = terms
    return True, sigma2, tau2, beta, cov_beta, -negative_log_likelihood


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

    # Missing-data patterns (blank cells only).
    missingness_by_subject: list[int] = [0 for _ in data.rows]
    missingness_by_condition: list[int] = [0 for _ in range(num_conditions)]
    missingness_pattern_counts: dict[tuple[int, ...], int] = {}
    for row_index, row in enumerate(data.rows):
        missing_conditions: list[int] = []
        for condition_index, group in enumerate(groups):
            raw = row[group.column_index] if group.column_index < len(row) else None
            if raw is None or (isinstance(raw, str) and raw.strip() == ""):
                missingness_by_subject[row_index] += 1
                missingness_by_condition[condition_index] += 1
                missing_conditions.append(condition_index)
        pattern = tuple(missing_conditions)
        missingness_pattern_counts[pattern] = missingness_pattern_counts.get(pattern, 0) + 1
    missingness_patterns = [
        RepeatedMeasuresMixedModelMissingnessPattern(
            missing_conditions=[groups[index].title for index in pattern],
            subjects=count,
        )
        for pattern, count in sorted(
            missingness_pattern_counts.items(),
            key=lambda item: (-item[1], item[0]),
        )
    ]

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

    # Fit full and null models when there are enough observations for the design.
    sufficient = observations >= num_conditions + 1
    if sufficient:
        full_success, full_sigma2, full_tau2, full_beta, full_cov_beta, full_loglik = _fit_model(
            subject_indices, condition_indices, values, num_subjects, num_conditions, True
        )
        null_success, null_sigma2, null_tau2, null_beta, null_cov_beta, null_loglik = _fit_model(
            subject_indices, condition_indices, values, num_subjects, num_conditions, False
        )
    else:
        full_success = null_success = False
        full_sigma2 = full_tau2 = 0.0
        full_loglik = null_loglik = 0.0
        full_beta = np.zeros(num_conditions, dtype=float)
        full_cov_beta = np.zeros((num_conditions, num_conditions), dtype=float)

    # The fit uses scaled values. Gaussian log-likelihood shifts by N * log(scale)
    # when scaling back to the original units; LRT is unchanged, but absolute
    # log-likelihood, AIC, and BIC must use original units to match R's lme.
    log_scale_shift = observations * math.log(scale)
    if full_success:
        full_loglik -= log_scale_shift
    if null_success:
        null_loglik -= log_scale_shift

    scale_squared = scale * scale
    subject_variance = _finite_or_none(full_tau2 * scale_squared) if full_success else None
    residual_variance = _finite_or_none(full_sigma2 * scale_squared) if full_success else None
    subject_sd = _finite_or_none(math.sqrt(full_tau2) * scale) if full_success else None
    residual_sd = _finite_or_none(math.sqrt(full_sigma2) * scale) if full_success else None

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
    emm_estimates: list[float] = []
    emm_cov = np.zeros((num_conditions, num_conditions), dtype=float)
    df_fixed = float(max(observations - num_subjects - num_conditions + 1, 1))
    if full_success:
        # Estimated marginal means use the fixed-effect transform.
        transform = _fixed_effect_transform(num_conditions)
        emm_values = transform @ full_beta
        emm_estimates.extend(float(value) for value in emm_values)
        # Covariance of EMMs = A * Cov(beta) * A^T.
        emm_cov = transform @ full_cov_beta @ transform.T
        for condition in range(num_conditions):
            se = math.sqrt(max(float(emm_cov[condition, condition]), 0.0))
            estimate = _finite_or_none(emm_estimates[condition] * scale)
            se_scaled = _finite_or_none(se * scale)
            t_value = None
            p_value = None
            if se_scaled and se_scaled != 0:
                t_value = (emm_estimates[condition] * scale) / (se * scale)
                p_value = _finite_or_none(float(2.0 * stats.t.sf(abs(t_value), df_fixed)))
            fixed_effects.append(
                RepeatedMeasuresMixedModelFixedEffect(
                    term=groups[condition].title,
                    estimate=estimate,
                    standard_error=se_scaled,
                    df=_finite_or_none(df_fixed),
                    statistic=_finite_or_none(t_value),
                    p_value=p_value,
                )
            )

    # Pairwise contrasts between estimated marginal means.
    contrasts: list[RepeatedMeasuresMixedModelContrast] = []
    if full_success:
        pairs: list[tuple[int, int]] = []
        for i in range(num_conditions):
            for j in range(i + 1, num_conditions):
                pairs.append((i, j))
        raw_p_values: list[float] = []
        contrast_rows: list[dict[str, float]] = []
        for i, j in pairs:
            difference = emm_estimates[j] - emm_estimates[i]
            variance = float(emm_cov[i, i] + emm_cov[j, j] - 2.0 * emm_cov[i, j])
            se = math.sqrt(max(variance, 0.0))
            t_value = difference / se if se > 0 else 0.0
            p_value = float(2.0 * stats.t.sf(abs(t_value), df_fixed))
            raw_p_values.append(p_value)
            contrast_rows.append(
                {
                    "i": i,
                    "j": j,
                    "difference": difference,
                    "se": se,
                    "t": t_value,
                    "p": p_value,
                }
            )
        # Adjust p-values.
        adjusted = _adjust_p_values(raw_p_values, params.adjustment)
        for contrast_row, p_adjusted in zip(contrast_rows, adjusted, strict=True):
            i = int(contrast_row["i"])
            j = int(contrast_row["j"])
            difference = contrast_row["difference"]
            se = contrast_row["se"]
            t_value = contrast_row["t"]
            alpha = params.alpha
            if params.adjustment == "bonferroni":
                critical = float(stats.t.ppf(1.0 - alpha / (2 * len(pairs)), df_fixed))
            else:
                critical = float(stats.t.ppf(1.0 - alpha / 2.0, df_fixed))
            margin = critical * se
            contrasts.append(
                RepeatedMeasuresMixedModelContrast(
                    group_a=groups[i].title,
                    group_b=groups[j].title,
                    estimate=_finite_or_none(difference * scale),
                    standard_error=_finite_or_none(se * scale),
                    df=_finite_or_none(df_fixed),
                    statistic=_finite_or_none(t_value),
                    p_value=_finite_or_none(contrast_row["p"]),
                    p_adjusted=_finite_or_none(p_adjusted),
                    ci_lower=_finite_or_none((difference - margin) * scale),
                    ci_upper=_finite_or_none((difference + margin) * scale),
                    rejected=bool(p_adjusted < alpha),
                )
            )

    # Residuals and subject influence diagnostics.
    residuals: list[RepeatedMeasuresMixedModelResidual] = []
    influence: list[RepeatedMeasuresMixedModelInfluence] = []
    subject_random_effects: list[RepeatedMeasuresMixedModelSubjectEffect] = []
    conditional_residuals_scaled: list[float] = []
    conditional_residuals_by_condition_scaled: list[list[float]] = [
        [] for _ in range(num_conditions)
    ]
    residual_normality = shapiro_wilk(np.asarray([], dtype=float))
    residual_homogeneity = bartlett_homogeneity([])
    if full_success:
        design_transform = _fixed_effect_transform(num_conditions)
        flag_threshold = 4.0 / max(num_subjects, 1)
        for subject in range(num_subjects):
            mask = subject_indices == subject
            if not np.any(mask):
                continue
            subject_values = values[mask]
            subject_conditions = condition_indices[mask]
            count = int(subject_values.size)
            covariance = np.eye(count, dtype=float) * full_sigma2
            covariance = covariance + np.ones((count, count), dtype=float) * full_tau2
            design = design_transform[subject_conditions]
            fitted = design @ full_beta
            scaled_residuals = subject_values - fitted
            denominator = full_sigma2 + count * full_tau2
            random_effect_scaled = (
                full_tau2 * float(np.sum(scaled_residuals)) / denominator
                if denominator != 0.0
                else 0.0
            )
            conditional_residuals = scaled_residuals - random_effect_scaled
            conditional_residuals_scaled.extend(float(value) for value in conditional_residuals)
            for index, condition in enumerate(subject_conditions):
                conditional_residuals_by_condition_scaled[int(condition)].append(
                    float(conditional_residuals[index])
                )
            solved_residuals = svd_solve(covariance, scaled_residuals)
            if solved_residuals is None:
                continue
            score = design.T @ solved_residuals
            delta = full_cov_beta @ score
            solved_delta = svd_solve(full_cov_beta, delta)
            cook = (
                float(delta @ solved_delta) / max(num_conditions, 1)
                if solved_delta is not None
                else 0.0
            )
            max_abs_standardized = 0.0
            for index, (_value, residual_scaled, condition) in enumerate(
                zip(subject_values, scaled_residuals, subject_conditions, strict=True)
            ):
                residual_original = float(residual_scaled * scale)
                standardized = (
                    residual_original / residual_sd
                    if residual_sd is not None and residual_sd > 0
                    else None
                )
                conditional_original = float(conditional_residuals[index] * scale)
                if standardized is not None:
                    max_abs_standardized = max(max_abs_standardized, abs(standardized))
                residuals.append(
                    RepeatedMeasuresMixedModelResidual(
                        subject=int(observed_subject_ids[subject]) + 1,
                        condition=groups[int(condition)].title,
                        fitted=_finite_or_none(float(fitted[index] * scale)),
                        residual=_finite_or_none(residual_original),
                        standardized_residual=_finite_or_none(standardized),
                        conditional_residual=_finite_or_none(conditional_original),
                    )
                )
            influence.append(
                RepeatedMeasuresMixedModelInfluence(
                    subject=int(observed_subject_ids[subject]) + 1,
                    cook_distance=_finite_or_none(cook),
                    max_abs_residual=_finite_or_none(max_abs_standardized),
                    flagged=bool(cook > flag_threshold or max_abs_standardized > 2.0),
                )
            )
            subject_random_effects.append(
                RepeatedMeasuresMixedModelSubjectEffect(
                    subject=int(observed_subject_ids[subject]) + 1,
                    random_effect=_finite_or_none(random_effect_scaled * scale),
                )
            )

    if full_success:
        residual_normality = shapiro_wilk(np.asarray(conditional_residuals_scaled, dtype=float))
        residual_homogeneity = bartlett_homogeneity(
            [np.asarray(group, dtype=float) for group in conditional_residuals_by_condition_scaled]
        )

    # Likelihood-ratio test.
    lrt_statistic: float | None = None
    lrt_p: float | None = None
    if full_success and null_success:
        statistic = 2.0 * (full_loglik - null_loglik)
        if math.isfinite(statistic) and statistic >= 0.0:
            lrt_statistic = statistic
            lrt_p = _finite_or_none(float(stats.chi2.sf(statistic, num_conditions - 1)))
            lrt_note = None
        else:
            lrt_note = "The likelihood-ratio test could not be computed reliably for these data."
    else:
        lrt_note = "The mixed model could not be fit."
    lrt_available = lrt_note is None

    omnibus_available = lrt_available
    omnibus_statistic = lrt_statistic
    omnibus_p = lrt_p
    omnibus_note = lrt_note

    aic: float | None = None
    bic: float | None = None
    if full_success:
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
        contrasts=contrasts,
        residuals=residuals,
        influence=influence,
        subject_random_effects=subject_random_effects,
        residual_normality=residual_normality,
        residual_homogeneity=residual_homogeneity,
        missingness_by_subject=missingness_by_subject,
        missingness_by_condition=missingness_by_condition,
        missingness_patterns=missingness_patterns,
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
