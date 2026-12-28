"""One-way repeated-measures ANOVA for Grouped tables.

Rows are subjects (or matched blocks) and each resolved group is one condition
column. Complete rows only are used; rows with a missing or non-numeric cell in
any condition are excluded listwise and counted. The univariate F test uses
``SS_conditions / (k - 1)`` over ``SS_error / ((n - 1)(k - 1))`` and matches
base R ``aov(y ~ condition + Error(subject/condition))``.

Sphericity diagnostics use an orthonormal contrast matrix: Mauchly's W and
p-value follow base R ``stats::mauchly.test()`` (including Box's second-order
correction), and Greenhouse-Geisser and Huynh-Feldt epsilons follow the
published one-group repeated-measures formulas. Values are divided by a power
of two before computation; F, p-values, eta squared, and sphericity diagnostics
are unchanged, while extreme finite inputs stay finite.
"""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from app.stats.column_data import (
    ParsedColumn,
    parse_numeric_column,
    power_of_two_scale,
)
from app.stats.common import NormalityTest, shapiro_wilk
from app.stats.grouping import resolve_grouped_columns
from app.stats.repeated_measures_anova_checks import build_checks
from app.stats.repeated_measures_anova_models import (
    RepeatedMeasuresAnovaColumn,
    RepeatedMeasuresAnovaEffect,
    RepeatedMeasuresAnovaGroupOption,
    RepeatedMeasuresAnovaGroupSummary,
    RepeatedMeasuresAnovaInput,
    RepeatedMeasuresAnovaInputError,
    RepeatedMeasuresAnovaOmnibus,
    RepeatedMeasuresAnovaParams,
    RepeatedMeasuresAnovaResult,
    RepeatedMeasuresAnovaRows,
    RepeatedMeasuresAnovaSphericity,
)
from app.stats.repeated_measures_anova_summary import summarize_repeated_measures_anova

__all__ = [
    "RepeatedMeasuresAnovaColumn",
    "RepeatedMeasuresAnovaInput",
    "RepeatedMeasuresAnovaInputError",
    "RepeatedMeasuresAnovaParams",
    "RepeatedMeasuresAnovaResult",
    "compute_repeated_measures_anova",
]

_ERROR_TOLERANCE = 1e-12


def _finite_or_none(value: float | None) -> float | None:
    if value is None:
        return None
    return value if math.isfinite(value) else None


def _clamped_probability(value: float | None) -> float | None:
    finite = _finite_or_none(value)
    if finite is None:
        return None
    return min(1.0, max(0.0, finite))


def _cell_status(raw: str | None) -> str:
    if raw is None or raw.strip() == "":
        return "missing"
    try:
        value = float(raw.strip())
    except ValueError:
        return "non_numeric"
    return "numeric" if math.isfinite(value) else "non_numeric"


def _resolve_groups(data: RepeatedMeasuresAnovaInput) -> list[RepeatedMeasuresAnovaGroupOption]:
    if data.kind != "grouped":
        raise RepeatedMeasuresAnovaInputError(
            "Repeated-measures ANOVA is supported for Grouped tables only."
        )
    resolved = resolve_grouped_columns(data.columns)
    groups: list[RepeatedMeasuresAnovaGroupOption] = []
    for index, group in enumerate(resolved):
        if len(group.column_indices) != 1:
            raise RepeatedMeasuresAnovaInputError(
                "Repeated-measures ANOVA requires each group to be one column; "
                f"group '{group.title}' contains {len(group.column_indices)} columns. "
                "Use one column per condition for repeated-measures data."
            )
        groups.append(
            RepeatedMeasuresAnovaGroupOption(
                group_index=index,
                title=group.title,
                column_index=group.column_indices[0],
            )
        )
    if len(groups) < 2:
        raise RepeatedMeasuresAnovaInputError(
            "At least two groups are required for repeated-measures ANOVA."
        )
    return groups


def _group_summary(
    group: RepeatedMeasuresAnovaGroupOption,
    parsed: ParsedColumn,
    scaled_values: np.ndarray,
    scale: float,
    subjects_used: int,
) -> RepeatedMeasuresAnovaGroupSummary:
    n = int(scaled_values.size)
    mean: float | None = None
    sd: float | None = None
    median: float | None = None
    q1: float | None = None
    q3: float | None = None
    iqr: float | None = None
    if n >= 1:
        mean = float(np.mean(scaled_values)) * scale
        q1_scaled, median_scaled, q3_scaled = (
            float(value) for value in np.quantile(scaled_values, [0.25, 0.5, 0.75], method="linear")
        )
        q1 = q1_scaled * scale
        median = median_scaled * scale
        q3 = q3_scaled * scale
        iqr = (q3_scaled - q1_scaled) * scale
    if n >= 2:
        sd = float(np.std(scaled_values, ddof=1)) * scale
    notes: list[str] = []
    if parsed.non_numeric:
        notes.append(f"{parsed.non_numeric} non-numeric or non-finite cell(s) were ignored.")
    return RepeatedMeasuresAnovaGroupSummary(
        group_index=group.group_index,
        title=group.title,
        column_index=group.column_index,
        n=subjects_used,
        missing=parsed.missing,
        non_numeric=parsed.non_numeric,
        mean=_finite_or_none(mean),
        sd=_finite_or_none(sd),
        median=_finite_or_none(median),
        q1=_finite_or_none(q1),
        q3=_finite_or_none(q3),
        iqr=_finite_or_none(iqr),
        normality=shapiro_wilk(scaled_values),
        notes=notes,
    )


def _empty_sphericity(note: str) -> RepeatedMeasuresAnovaSphericity:
    return RepeatedMeasuresAnovaSphericity(available=False, note=note)


def _sphericity(
    scaled: np.ndarray,
    *,
    f_value: float | None,
    p_value: float | None,
    df1: int,
    df2: int,
    n: int,
    k: int,
    error_zero: bool,
) -> RepeatedMeasuresAnovaSphericity:
    if k == 2:
        return RepeatedMeasuresAnovaSphericity(
            available=True,
            mauchly_available=False,
            greenhouse_geisser_epsilon=1.0,
            greenhouse_geisser_df1=float(df1),
            greenhouse_geisser_df2=float(df2),
            greenhouse_geisser_p_value=p_value,
            huynh_feldt_epsilon=1.0,
            huynh_feldt_df1=float(df1),
            huynh_feldt_df2=float(df2),
            huynh_feldt_p_value=p_value,
            note=(
                "Mauchly's test is not applicable with two conditions; "
                "sphericity holds automatically."
            ),
        )
    if n <= k or n < 2:
        return _empty_sphericity(
            "More subjects than conditions are required for sphericity diagnostics."
        )
    def singular() -> RepeatedMeasuresAnovaSphericity:
        return _empty_sphericity(
            "Contrast covariance matrix is singular; sphericity diagnostics are not computable."
        )

    if error_zero:
        return singular()

    covariance = np.cov(scaled, rowvar=False, ddof=1)
    covariance = np.atleast_2d(covariance)
    base = np.eye(k)[:, 1:] - np.eye(k)[:, :1]
    try:
        contrast, triangular = np.linalg.qr(base, mode="reduced")
    except np.linalg.LinAlgError:
        return singular()
    diagonal = np.abs(np.diag(triangular))
    if (
        contrast.shape != base.shape
        or diagonal.shape != (k - 1,)
        or not np.all(np.isfinite(contrast))
        or not np.all(np.isfinite(diagonal))
        or diagonal.max() <= 0.0
        or diagonal.min() <= diagonal.max() * _ERROR_TOLERANCE
    ):
        return singular()
    p = k - 1
    contrast_cov = contrast.T @ covariance @ contrast
    contrast_cov = (contrast_cov + contrast_cov.T) / 2.0
    if not np.all(np.isfinite(contrast_cov)):
        return singular()
    try:
        raw_eigenvalues = np.linalg.eigvalsh(contrast_cov)
    except np.linalg.LinAlgError:
        return singular()
    if raw_eigenvalues.shape != (p,) or not np.all(np.isfinite(raw_eigenvalues)):
        return singular()
    eigenvalues = np.clip(raw_eigenvalues, 0.0, None)
    max_eigenvalue = float(eigenvalues.max()) if eigenvalues.size else 0.0
    if (
        not math.isfinite(max_eigenvalue)
        or max_eigenvalue <= 0.0
        or float(eigenvalues.min()) <= max_eigenvalue * _ERROR_TOLERANCE
    ):
        return singular()
    trace = float(eigenvalues.sum())
    trace_sq = float((eigenvalues * eigenvalues).sum())
    determinant = float(np.prod(eigenvalues))
    if (
        not math.isfinite(trace)
        or trace <= 0.0
        or not math.isfinite(determinant)
        or determinant <= 0.0
    ):
        return singular()

    gg = (trace * trace) / (p * trace_sq)
    gg = min(1.0, max(1.0 / p, gg))
    denominator = p * (n - 1 - p * gg)
    if denominator <= 0.0:
        return _empty_sphericity("Huynh-Feldt epsilon is not computable for these data.")
    hf = min(1.0, (n * p * gg - 2.0) / denominator)
    if not math.isfinite(hf):
        return _empty_sphericity("Huynh-Feldt epsilon is not computable for these data.")

    def corrected_p(epsilon: float) -> float | None:
        if f_value is None or not math.isfinite(f_value):
            return None
        return _clamped_probability(float(stats.f.sf(f_value, epsilon * df1, epsilon * df2)))

    log_w = float(np.log(determinant)) - p * math.log(trace / p)
    mauchly_w: float | None = None
    mauchly_p: float | None = None
    if math.isfinite(log_w):
        w_value = math.exp(log_w)
        if math.isfinite(w_value):
            mauchly_w = w_value
        n_df = n - 1
        rho = 1.0 - (2.0 * p * p + p + 2.0) / (6.0 * p * n_df)
        z_value = -n_df * rho * log_w
        mauchly_df = p * (p + 1) // 2 - 1
        if rho > 0.0 and mauchly_df > 0 and math.isfinite(z_value):
            p1 = float(stats.chi2.sf(z_value, mauchly_df))
            p2 = float(stats.chi2.sf(z_value, mauchly_df + 4))
            w2 = (
                (p + 2.0)
                * (p - 1.0)
                * (p - 2.0)
                * (2.0 * p**3 + 6.0 * p**2 + 3.0 * k + 2.0)
                / (288.0 * (n_df * p * rho) ** 2)
            )
            mauchly_p = _clamped_probability(p1 + w2 * (p2 - p1))
    mauchly_available = mauchly_w is not None and mauchly_p is not None
    note = None
    if not mauchly_available:
        note = "Mauchly's test was not computable, but epsilon estimates were computed."
    return RepeatedMeasuresAnovaSphericity(
        available=True,
        mauchly_available=mauchly_available,
        mauchly_w=_finite_or_none(mauchly_w),
        mauchly_df=(p * (p + 1) // 2 - 1) if mauchly_available else None,
        mauchly_p_value=mauchly_p,
        greenhouse_geisser_epsilon=_finite_or_none(gg),
        greenhouse_geisser_df1=_finite_or_none(gg * df1),
        greenhouse_geisser_df2=_finite_or_none(gg * df2),
        greenhouse_geisser_p_value=corrected_p(gg),
        huynh_feldt_epsilon=_finite_or_none(hf),
        huynh_feldt_df1=_finite_or_none(hf * df1),
        huynh_feldt_df2=_finite_or_none(hf * df2),
        huynh_feldt_p_value=corrected_p(hf),
        note=note,
    )


def compute_repeated_measures_anova(
    data: RepeatedMeasuresAnovaInput, params: RepeatedMeasuresAnovaParams
) -> RepeatedMeasuresAnovaResult:
    """Run one-way repeated-measures ANOVA on aligned Grouped-table rows."""
    groups = _resolve_groups(data)
    num_groups = len(groups)
    parsed = [parse_numeric_column(data.rows, group.column_index) for group in groups]
    values_by_row = [
        dict(zip(parsed_group.row_indices, parsed_group.values, strict=True))
        for parsed_group in parsed
    ]

    used_rows: list[int] = []
    raw_rows: list[list[float]] = []
    excluded_rows = 0
    excluded_missing_cells = 0
    excluded_non_numeric_cells = 0
    for row_index in range(len(data.rows)):
        row_values = [values.get(row_index) for values in values_by_row]
        if all(value is not None for value in row_values):
            used_rows.append(row_index)
            raw_rows.append([float(value) for value in row_values if value is not None])
            continue
        excluded_rows += 1
        row = data.rows[row_index]
        for group in groups:
            raw = row[group.column_index] if group.column_index < len(row) else None
            status = _cell_status(raw)
            if status == "missing":
                excluded_missing_cells += 1
            elif status == "non_numeric":
                excluded_non_numeric_cells += 1

    all_values = [value for row in raw_rows for value in row]
    max_absolute = max([abs(value) for value in all_values] + [0.0])
    scale = power_of_two_scale(max_absolute)
    n = len(raw_rows)
    scaled_rows = [[value / scale for value in row] for row in raw_rows]

    if n >= 1:
        y = np.asarray(scaled_rows, dtype=float)
        grand_mean = float(np.mean(y))
        subject_means = np.mean(y, axis=1)
        condition_means = np.mean(y, axis=0)
        ss_total = float(np.sum((y - grand_mean) ** 2))
        ss_subjects = float(num_groups * np.sum((subject_means - grand_mean) ** 2))
        ss_conditions = float(n * np.sum((condition_means - grand_mean) ** 2))
        residuals = y - subject_means[:, None] - condition_means[None, :] + grand_mean
        ss_error = float(np.sum(residuals**2))
    else:
        y = np.zeros((0, num_groups), dtype=float)
        condition_means = np.zeros(num_groups, dtype=float)
        residuals = np.zeros((0, num_groups), dtype=float)
        ss_total = 0.0
        ss_subjects = 0.0
        ss_conditions = 0.0
        ss_error = 0.0

    error_zero = n >= 2 and ss_error <= _ERROR_TOLERANCE * ss_total
    if error_zero:
        ss_error = 0.0
        residuals = np.zeros_like(residuals)
    if n < 2:
        ss_error = 0.0
        residuals = np.zeros_like(residuals)

    df_conditions = num_groups - 1
    df_subjects = max(n - 1, 0)
    df_error = max(n - 1, 0) * (num_groups - 1)
    df_total = n * num_groups - 1 if n >= 1 else 0

    ms_conditions = ss_conditions / df_conditions if df_conditions > 0 else None
    ms_subjects = ss_subjects / df_subjects if df_subjects > 0 else None
    ms_error = ss_error / df_error if df_error > 0 else None

    f_value: float | None = None
    p_value: float | None = None
    partial_eta: float | None = None
    note: str | None = None
    available = False
    if n < 2:
        note = "At least two complete subjects are required"
    elif ms_error is None or not math.isfinite(ms_error) or ms_error <= 0.0:
        note = "Within-subject error variance is zero; F is undefined"
    elif (
        not math.isfinite(ss_conditions)
        or not math.isfinite(ss_error)
        or ms_conditions is None
        or not math.isfinite(ms_conditions)
    ):
        note = "Repeated-measures ANOVA is not computable for these data"
    else:
        candidate_f = ms_conditions / ms_error
        candidate_p = float(stats.f.sf(candidate_f, df_conditions, df_error))
        if math.isfinite(candidate_f) and math.isfinite(candidate_p):
            f_value = candidate_f
            p_value = _clamped_probability(candidate_p)
            available = True
            eta_denominator = ss_conditions + ss_error
            if eta_denominator > 0.0 and math.isfinite(eta_denominator):
                partial_eta = _finite_or_none(ss_conditions / eta_denominator)
        else:
            note = "Repeated-measures ANOVA is not computable for these data"

    scale_squared = scale * scale
    effects = [
        RepeatedMeasuresAnovaEffect(
            source="Conditions",
            ss=_finite_or_none(ss_conditions * scale_squared),
            df=df_conditions,
            ms=(
                _finite_or_none(ms_conditions * scale_squared)
                if ms_conditions is not None
                else None
            ),
            statistic=_finite_or_none(f_value),
            p_value=p_value,
            partial_eta_squared=partial_eta,
        ),
        RepeatedMeasuresAnovaEffect(
            source="Subjects",
            ss=_finite_or_none(ss_subjects * scale_squared),
            df=df_subjects,
            ms=_finite_or_none(ms_subjects * scale_squared) if ms_subjects is not None else None,
        ),
        RepeatedMeasuresAnovaEffect(
            source="Error (Subjects x Conditions)",
            ss=_finite_or_none(ss_error * scale_squared),
            df=df_error,
            ms=_finite_or_none(ms_error * scale_squared) if ms_error is not None else None,
        ),
        RepeatedMeasuresAnovaEffect(
            source="Total",
            ss=_finite_or_none(ss_total * scale_squared),
            df=df_total,
        ),
    ]

    group_summaries: list[RepeatedMeasuresAnovaGroupSummary] = []
    for group_index, (group, parsed_group) in enumerate(zip(groups, parsed, strict=True)):
        column_values = (
            np.asarray([row[group_index] for row in scaled_rows], dtype=float)
            if n >= 1
            else np.zeros(0, dtype=float)
        )
        group_summaries.append(_group_summary(group, parsed_group, column_values, scale, n))

    residual_normality: NormalityTest = (
        shapiro_wilk(residuals.ravel()) if n >= 1 else shapiro_wilk(np.zeros(0))
    )
    sphericity = _sphericity(
        y,
        f_value=f_value,
        p_value=p_value,
        df1=df_conditions,
        df2=df_error,
        n=n,
        k=num_groups,
        error_zero=error_zero,
    )

    omnibus = RepeatedMeasuresAnovaOmnibus(
        available=available,
        statistic=_finite_or_none(f_value),
        df1=df_conditions,
        df2=df_error,
        p_value=p_value,
        partial_eta_squared=partial_eta,
        subjects=n,
        num_groups=num_groups,
        note=note,
    )
    result = RepeatedMeasuresAnovaResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        groups=groups,
        rows=RepeatedMeasuresAnovaRows(
            total_rows=len(data.rows),
            subjects_used=n,
            excluded_rows=excluded_rows,
            excluded_missing_cells=excluded_missing_cells,
            excluded_non_numeric_cells=excluded_non_numeric_cells,
        ),
        group_summaries=group_summaries,
        effects=effects,
        residual_normality=residual_normality,
        sphericity=sphericity,
        omnibus=omnibus,
        checks=[],
        summary="",
    )
    result.checks = build_checks(result)
    result.summary = summarize_repeated_measures_anova(result)
    return result
