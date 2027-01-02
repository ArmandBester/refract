"""Nested mixed model for grouped (nested) tables."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy import stats
from statsmodels.regression.mixed_linear_model import MixedLM

from app.stats.column_data import parse_numeric_column, power_of_two_scale
from app.stats.common import AssumptionCheck, bartlett_homogeneity, shapiro_wilk
from app.stats.grouping import resolve_grouped_columns
from app.stats.nested_models import (
    NestedColumn,
    NestedContrast,
    NestedFixedEffect,
    NestedGroupOption,
    NestedGroupSummary,
    NestedInput,
    NestedInputError,
    NestedLikelihoodRatio,
    NestedOmnibus,
    NestedParams,
    NestedResidual,
    NestedResult,
    NestedRows,
    NestedSubcolumnSummary,
    NestedVarianceComponent,
)


def _finite_or_none(value: float | None) -> float | None:
    if value is None:
        return None
    return value if math.isfinite(value) else None

def _resolve_groups(data: NestedInput) -> list[tuple[int, Any]]:
    if data.kind != "grouped":
        raise NestedInputError("The nested analysis is supported for Grouped tables only.")
    resolved = resolve_grouped_columns(data.columns)
    groups = []
    for index, group in enumerate(resolved):
        if len(group.column_indices) < 1:
            raise NestedInputError(f"Group '{group.title}' has no subcolumns.")
        groups.append((index, group))
    if len(groups) < 2:
        raise NestedInputError("At least two groups are required for the nested analysis.")
    return groups

def _fit_model(
    block_values: list[np.ndarray],
    block_conditions: list[int],
    num_conditions: int,
    reml: bool = False,
) -> tuple[bool, float, float, np.ndarray, np.ndarray, float]:
    import warnings

    def unavailable() -> tuple[bool, float, float, np.ndarray, np.ndarray, float]:
        empty = np.zeros(num_conditions, dtype=float)
        return (False, 0.0, 0.0, empty, np.outer(empty, empty), 0.0)

    try:
        y = np.concatenate([np.asarray(values, dtype=float) for values in block_values])
        group_sizes = [int(np.asarray(values, dtype=float).size) for values in block_values]
        groups = np.repeat(np.arange(len(block_values), dtype=int), group_sizes)
        design = np.zeros((y.size, num_conditions), dtype=float)
        offset = 0
        for values, condition in zip(block_values, block_conditions, strict=True):
            n = int(np.asarray(values, dtype=float).size)
            design[offset : offset + n, int(condition)] = 1.0
            offset += n
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            model = MixedLM(y, design, groups=groups)
            result = model.fit(method="powell", reml=reml)
        if not np.all(np.isfinite(result.fe_params)):
            return unavailable()
        sigma2 = float(result.scale)
        tau2 = float(np.asarray(result.cov_re, dtype=float).reshape(-1)[0])
        if not (math.isfinite(sigma2) and math.isfinite(tau2) and sigma2 > 0):
            return unavailable()
        if tau2 < 0.0:
            tau2 = 0.0
        beta = np.asarray(result.fe_params, dtype=float).reshape(-1)
        variance_matrix = np.where(groups[:, None] == groups[None, :], tau2, 0.0)
        variance_matrix[np.arange(y.size), np.arange(y.size)] += sigma2
        try:
            inverse_variance = np.linalg.inv(variance_matrix)
        except np.linalg.LinAlgError:
            return unavailable()
        cov_beta = np.linalg.inv(design.T @ inverse_variance @ design)
        if cov_beta.shape != (num_conditions, num_conditions) or not np.all(
            np.isfinite(cov_beta)
        ):
            return unavailable()
        loglik = float(result.llf)
        if not math.isfinite(loglik):
            return unavailable()
        return True, sigma2, tau2, beta, cov_beta, loglik
    except Exception:
        return unavailable()

def compute_nested(data: NestedInput, params: NestedParams) -> NestedResult:
    groups_resolved = _resolve_groups(data)
    num_conditions = len(groups_resolved)

    subcolumn_values: list[np.ndarray] = []  # scaled
    subcolumn_conditions: list[int] = []
    subcolumn_meta: list[tuple[int, int, str]] = []  # (group_index, column_index, title)
    group_subcolumn_indices: list[list[int]] = [[] for _ in range(num_conditions)]

    parsed_by_column: dict[int, Any] = {}
    all_values: list[float] = []
    for _group_index, (_idx, group) in enumerate(groups_resolved):
        for column_index in group.column_indices:
            parsed = parse_numeric_column(data.rows, column_index)
            parsed_by_column[column_index] = parsed
            all_values.extend(parsed.values)

    max_abs = max([abs(v) for v in all_values] + [0.0])
    scale = power_of_two_scale(max_abs)

    missing_cells = 0
    non_numeric_cells = 0
    for group_index, (_idx, group) in enumerate(groups_resolved):
        for column_index in group.column_indices:
            parsed = parsed_by_column[column_index]
            missing_cells += parsed.missing
            non_numeric_cells += parsed.non_numeric
            values_scaled = np.asarray(parsed.values, dtype=float) / scale
            subcolumn_values.append(values_scaled)
            subcolumn_conditions.append(group_index)
            title = (
                data.columns[column_index].title
                if column_index < len(data.columns)
                else f"Column {column_index + 1}"
            )
            subcolumn_meta.append((group_index, column_index, title))
            group_subcolumn_indices[group_index].append(len(subcolumn_values) - 1)

    subcolumn_count = len(subcolumn_values)
    observation_count = int(sum(v.size for v in subcolumn_values))

    group_summaries: list[NestedGroupSummary] = []
    subcolumn_summaries: list[NestedSubcolumnSummary] = []
    for group_index, (_idx, group) in enumerate(groups_resolved):
        block_indices = group_subcolumn_indices[group_index]
        group_values_scaled: list[float] = []
        subcolumn_means_scaled: list[float] = []
        for bi in block_indices:
            group_values_scaled.extend(float(v) for v in subcolumn_values[bi])
            if subcolumn_values[bi].size >= 1:
                subcolumn_means_scaled.append(float(np.mean(subcolumn_values[bi])))
        group_values_orig = [v * scale for v in group_values_scaled]
        n = len(group_values_orig)
        mean = float(np.mean(group_values_orig)) if n >= 1 else None
        sd = float(np.std(group_values_orig, ddof=1)) if n >= 2 else None
        median = float(np.median(group_values_orig)) if n >= 1 else None
        notes: list[str] = []
        group_missing = 0
        group_nonnum = 0
        for column_index in group.column_indices:
            parsed = parsed_by_column[column_index]
            group_missing += parsed.missing
            group_nonnum += parsed.non_numeric
        if group_nonnum:
            notes.append(f"{group_nonnum} non-numeric or non-finite cell(s) were ignored.")
        group_summaries.append(
            NestedGroupSummary(
                group_index=group_index,
                title=group.title,
                subcolumn_count=len(group.column_indices),
                n=n,
                missing=group_missing,
                non_numeric=group_nonnum,
                mean=_finite_or_none(mean),
                sd=_finite_or_none(sd),
                median=_finite_or_none(median),
                subcolumn_spread=_finite_or_none(
                    float(np.std(subcolumn_means_scaled, ddof=1)) * scale
                    if len(subcolumn_means_scaled) >= 2
                    else None
                ),
                normality=shapiro_wilk(np.asarray(group_values_scaled, dtype=float)),
                notes=notes,
            )
        )
        for bi in block_indices:
            gi, column_index, title = subcolumn_meta[bi]
            vals = subcolumn_values[bi] * scale
            subcolumn_summaries.append(
                NestedSubcolumnSummary(
                    group_index=gi,
                    group_title=group.title,
                    column_index=column_index,
                    title=title,
                    n=int(vals.size),
                    mean=_finite_or_none(float(np.mean(vals))) if vals.size >= 1 else None,
                    sd=_finite_or_none(float(np.std(vals, ddof=1))) if vals.size >= 2 else None,
                )
            )

    sufficient = observation_count >= num_conditions + 1 and subcolumn_count >= 2
    reml = bool(params.reml)
    if sufficient:
        full_success, full_sigma2, full_tau2, full_beta, full_cov, full_loglik = _fit_model(
            subcolumn_values, subcolumn_conditions, num_conditions, reml
        )
        null_blocks = subcolumn_values
        null_conditions = [0 for _ in subcolumn_conditions]
        null_success, null_sigma2, null_tau2, null_beta, null_cov, null_loglik = _fit_model(
            null_blocks, null_conditions, 1, reml
        )
    else:
        full_success = null_success = False
        full_sigma2 = full_tau2 = 0.0
        full_loglik = null_loglik = 0.0
        full_beta = np.zeros(num_conditions, dtype=float)
        full_cov = np.zeros((num_conditions, num_conditions), dtype=float)

    if full_success:
        full_loglik -= observation_count * math.log(scale)
    if null_success:
        null_loglik -= observation_count * math.log(scale)

    scale_sq = scale * scale
    subcolumn_variance = _finite_or_none(full_tau2 * scale_sq) if full_success else None
    subcolumn_sd = _finite_or_none(math.sqrt(full_tau2) * scale) if full_success else None
    residual_variance = _finite_or_none(full_sigma2 * scale_sq) if full_success else None
    residual_sd = _finite_or_none(math.sqrt(full_sigma2) * scale) if full_success else None

    variance_components = [
        NestedVarianceComponent(
            source="Subcolumns (random intercept)", variance=subcolumn_variance, sd=subcolumn_sd
        ),
        NestedVarianceComponent(source="Residual", variance=residual_variance, sd=residual_sd),
    ]

    fixed_effects: list[NestedFixedEffect] = []
    df_fixed = float(max(subcolumn_count - num_conditions, 1))
    if full_success:
        for condition in range(num_conditions):
            se = math.sqrt(max(float(full_cov[condition, condition]), 0.0))
            estimate = _finite_or_none(float(full_beta[condition] * scale))
            se_scaled = _finite_or_none(se * scale)
            t_value = None
            p_value = None
            if se > 0:
                t_value = float(full_beta[condition] / se)
                p_value = _finite_or_none(float(2.0 * stats.t.sf(abs(t_value), df_fixed)))
            fixed_effects.append(
                NestedFixedEffect(
                    group_index=condition,
                    title=groups_resolved[condition][1].title,
                    estimate=estimate,
                    standard_error=se_scaled,
                    df=_finite_or_none(df_fixed),
                    statistic=_finite_or_none(t_value),
                    p_value=p_value,
                )
            )

    lrt_statistic: float | None = None
    lrt_p: float | None = None
    lrt_note: str | None = None
    if reml:
        lrt_note = "The likelihood-ratio test requires ML, not REML."
    elif full_success and null_success:
        statistic = 2.0 * (full_loglik - null_loglik)
        if math.isfinite(statistic) and statistic >= 0.0:
            lrt_statistic = statistic
            lrt_p = _finite_or_none(float(stats.chi2.sf(statistic, num_conditions - 1)))
        else:
            lrt_note = "The likelihood-ratio test could not be computed reliably."
    else:
        lrt_note = "The mixed model could not be fit."
    omnibus_available = bool(full_success and null_success and lrt_statistic is not None)

    contrasts: list[NestedContrast] = []
    if full_success:
        pairs = [(i, j) for i in range(num_conditions) for j in range(i + 1, num_conditions)]
        raw_p: list[float] = []
        rows_data: list[dict[str, Any]] = []
        for i, j in pairs:
            difference = float(full_beta[j] - full_beta[i])
            variance = float(full_cov[i, i] + full_cov[j, j] - 2.0 * full_cov[i, j])
            se = math.sqrt(max(variance, 0.0))
            t_value = difference / se if se > 0 else 0.0
            p_value = float(2.0 * stats.t.sf(abs(t_value), df_fixed))
            raw_p.append(p_value)
            rows_data.append(
                {"i": i, "j": j, "difference": difference, "se": se, "t": t_value, "p": p_value}
            )
        adjustment = params.adjustment.lower()
        if adjustment == "bonferroni":
            adjusted = [min(1.0, p * len(raw_p)) for p in raw_p]
        elif adjustment == "none":
            adjusted = list(raw_p)
        else:
            order = sorted(range(len(raw_p)), key=lambda idx: raw_p[idx])
            adjusted = [0.0] * len(raw_p)
            running = 0.0
            for rank, idx in enumerate(order):
                value = raw_p[idx] * (len(raw_p) - rank)
                running = max(running, value)
                adjusted[idx] = min(1.0, running)
        alpha = params.alpha
        if params.adjustment.lower() == "bonferroni":
            critical = float(stats.t.ppf(1.0 - alpha / (2.0 * len(pairs)), df_fixed))
        else:
            critical = float(stats.t.ppf(1.0 - alpha / 2.0, df_fixed))
        for row, p_adj in zip(rows_data, adjusted, strict=True):
            i = row["i"]
            j = row["j"]
            difference = row["difference"]
            se = row["se"]
            margin = critical * se
            contrasts.append(
                NestedContrast(
                    group_a_index=i,
                    group_b_index=j,
                    group_a_title=groups_resolved[i][1].title,
                    group_b_title=groups_resolved[j][1].title,
                    estimate=_finite_or_none(difference * scale),
                    standard_error=_finite_or_none(se * scale),
                    df=_finite_or_none(df_fixed),
                    statistic=_finite_or_none(row["t"]),
                    p_value=_finite_or_none(row["p"]),
                    p_adjusted=_finite_or_none(p_adj),
                    ci_lower=_finite_or_none((difference - margin) * scale),
                    ci_upper=_finite_or_none((difference + margin) * scale),
                    rejected=bool(p_adj < alpha),
                )
            )

    conditional_residuals_scaled: list[float] = []
    conditional_by_subcolumn: list[list[float]] = [[] for _ in range(subcolumn_count)]
    residuals_for_normality = np.asarray([], dtype=float)
    nested_residuals: list[NestedResidual] = []
    if full_success:
        for idx, (values, condition) in enumerate(
            zip(subcolumn_values, subcolumn_conditions, strict=True)
        ):
            n = int(values.size)
            design = np.zeros((n, num_conditions), dtype=float)
            design[:, condition] = 1.0
            fitted = design @ full_beta
            raw_residual = values - fitted
            random_effect = full_tau2 * float(np.sum(raw_residual)) / (full_sigma2 + n * full_tau2)
            conditional = raw_residual - random_effect
            conditional_residuals_scaled.extend(float(v) for v in conditional)
            conditional_by_subcolumn[idx].extend(float(v) for v in conditional)
            condition_title = groups_resolved[condition][1].title
            fitted_original = float(full_beta[condition] * scale)
            residual_scale = math.sqrt(full_sigma2) * scale if full_sigma2 > 0 else None
            for _raw_value, conditional_value in zip(raw_residual, conditional, strict=True):
                standardized = None
                if residual_scale not in (None, 0.0):
                    standardized = float((conditional_value * scale) / residual_scale)
                nested_residuals.append(
                    NestedResidual(
                        condition=condition_title,
                        fitted=_finite_or_none(fitted_original),
                        residual=_finite_or_none(float(conditional_value * scale)),
                        standardized_residual=_finite_or_none(standardized),
                    )
                )
        residuals_for_normality = np.asarray(conditional_residuals_scaled, dtype=float)

    residual_normality = (
        shapiro_wilk(residuals_for_normality)
        if residuals_for_normality.size >= 3
        else shapiro_wilk(np.asarray([], dtype=float))
    )
    residual_homogeneity = bartlett_homogeneity(
        [np.asarray(group, dtype=float) for group in conditional_by_subcolumn if len(group) >= 2]
    )

    checks: list[AssumptionCheck] = []
    checks.append(
        AssumptionCheck(
            name="Gaussian residuals",
            status=(
                "passed"
                if residual_normality.available
                and residual_normality.p_value is not None
                and residual_normality.p_value >= params.alpha
                else "warning"
            ),
            detail=residual_normality.note or "",
        )
    )
    checks.append(
        AssumptionCheck(
            name="Homogeneity of variance",
            status=(
                "passed"
                if residual_homogeneity.available
                and residual_homogeneity.p_value is not None
                and residual_homogeneity.p_value >= params.alpha
                else "warning"
            ),
            detail=residual_homogeneity.note or "",
        )
    )

    summary = (
        f"Nested mixed model with {num_conditions} groups and {subcolumn_count} subcolumns "
        f"({observation_count} observations). "
    )
    if omnibus_available:
        summary += (
            f"Likelihood-ratio test: chi2({num_conditions - 1}) = "
            f"{lrt_statistic:.4g}, p = {lrt_p:.4g}. "
        )
    else:
        summary += "The model could not be fit. "

    group_options = [
        NestedGroupOption(
            group_index=group_index,
            title=group.title,
            column_indices=list(group.column_indices),
        )
        for group_index, (_idx, group) in enumerate(groups_resolved)
    ]

    rows = NestedRows(
        total_rows=int(len(data.rows)),
        groups=num_conditions,
        subcolumns=subcolumn_count,
        observations=observation_count,
        missing_cells=missing_cells,
        non_numeric_cells=non_numeric_cells,
    )
    omnibus = NestedOmnibus(
        available=omnibus_available,
        statistic=_finite_or_none(lrt_statistic),
        df=int(num_conditions - 1) if omnibus_available else None,
        p_value=lrt_p,
        groups=num_conditions,
        subcolumns=subcolumn_count,
        observations=observation_count,
        note=lrt_note,
    )
    likelihood_ratio = NestedLikelihoodRatio(
        available=omnibus_available,
        statistic=_finite_or_none(lrt_statistic),
        df=int(num_conditions - 1) if omnibus_available else None,
        p_value=lrt_p,
        log_likelihood_null=_finite_or_none(null_loglik) if null_success else None,
        log_likelihood_full=_finite_or_none(full_loglik) if full_success else None,
        note=lrt_note,
    )
    aic = None
    bic = None
    if full_success:
        k = num_conditions + 2
        aic = _finite_or_none(2 * k - 2 * full_loglik)
        bic = _finite_or_none(k * math.log(max(observation_count, 1)) - 2 * full_loglik)

    result = NestedResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        groups=group_options,
        group_summaries=group_summaries,
        subcolumns=subcolumn_summaries,
        rows=rows,
        fixed_effects=fixed_effects,
        variance_components=variance_components,
        subcolumn_variance=subcolumn_variance,
        subcolumn_sd=subcolumn_sd,
        residual_variance=residual_variance,
        residual_sd=residual_sd,
        residuals=nested_residuals,
        residual_normality=residual_normality,
        residual_homogeneity=residual_homogeneity,
        omnibus=omnibus,
        likelihood_ratio=likelihood_ratio,
        log_likelihood_null=_finite_or_none(null_loglik) if null_success else None,
        log_likelihood_full=_finite_or_none(full_loglik) if full_success else None,
        aic=aic,
        bic=bic,
        contrasts=contrasts,
        checks=checks,
        summary=summary,
    )
    return result

__all__ = [
    "NestedColumn",
    "NestedInput",
    "NestedInputError",
    "NestedParams",
    "NestedResult",
    "compute_nested",
]
