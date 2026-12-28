"""Repeated-measures two-way ANOVA for Grouped tables (mixed design).

One between-subjects factor A comes from resolved group headers; one
within-subjects factor B comes from matching subcolumn titles. Rows within
each Factor A group are subjects measured at every Factor B level. Rows with a
missing or non-numeric cell in any Factor B condition are excluded listwise
within that group and counted.

The univariate between-subjects test compares ``MS_A`` with the subjects
within A error term, matching base R
``aov(y ~ A * B + Error(subject))``. Factor B and the A x B interaction are
tested against the within-subject residual. Sphericity diagnostics use the
pooled within-group covariance matrix; Mauchly's W and p follow base R
``stats::mauchly.test(lm(cbind(B...) ~ A))`` and Greenhouse-Geisser (1959) and
Huynh-Feldt (1976) epsilon formulas for the mixed design. Values are divided by
a power of two before computation so extreme finite inputs stay finite.
"""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from app.stats.column_data import ParsedColumn, parse_numeric_column, power_of_two_scale
from app.stats.common import NormalityTest, shapiro_wilk
from app.stats.grouping import resolve_grouped_columns
from app.stats.repeated_measures_two_way_anova_checks import build_checks
from app.stats.repeated_measures_two_way_anova_models import (
    RepeatedMeasuresTwoWayAnovaCellSummary,
    RepeatedMeasuresTwoWayAnovaColumn,
    RepeatedMeasuresTwoWayAnovaEffect,
    RepeatedMeasuresTwoWayAnovaGroupOption,
    RepeatedMeasuresTwoWayAnovaInput,
    RepeatedMeasuresTwoWayAnovaInputError,
    RepeatedMeasuresTwoWayAnovaParams,
    RepeatedMeasuresTwoWayAnovaResult,
    RepeatedMeasuresTwoWayAnovaRows,
    RepeatedMeasuresTwoWayAnovaRowsGroup,
    RepeatedMeasuresTwoWayAnovaSphericity,
    RepeatedMeasuresTwoWayAnovaSphericityCorrection,
)
from app.stats.repeated_measures_two_way_anova_summary import (
    summarize_repeated_measures_two_way_anova,
)

__all__ = [
    "RepeatedMeasuresTwoWayAnovaColumn",
    "RepeatedMeasuresTwoWayAnovaInput",
    "RepeatedMeasuresTwoWayAnovaInputError",
    "RepeatedMeasuresTwoWayAnovaParams",
    "RepeatedMeasuresTwoWayAnovaResult",
    "compute_repeated_measures_two_way_anova",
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


def _resolve_design(
    data: RepeatedMeasuresTwoWayAnovaInput,
) -> tuple[
    list[RepeatedMeasuresTwoWayAnovaGroupOption],
    list[str],
    list[str],
]:
    if data.kind != "grouped":
        raise RepeatedMeasuresTwoWayAnovaInputError(
            "Repeated-measures two-way ANOVA is supported for Grouped tables only."
        )
    resolved = resolve_grouped_columns(data.columns)
    if len(resolved) < 2:
        raise RepeatedMeasuresTwoWayAnovaInputError("At least two Factor A levels are required.")
    factor_a_levels = [group.title for group in resolved]
    factor_b_levels: list[str] = []
    for group in resolved:
        seen: list[str] = []
        for index in group.column_indices:
            title = data.columns[index].title
            if title in seen:
                raise RepeatedMeasuresTwoWayAnovaInputError(
                    "Each Factor A group must contain exactly one column per Factor B "
                    f"level; group '{group.title}' repeats '{title}'."
                )
            seen.append(title)
            if title not in factor_b_levels:
                factor_b_levels.append(title)
    if len(factor_b_levels) < 2:
        raise RepeatedMeasuresTwoWayAnovaInputError("At least two Factor B levels are required.")
    groups: list[RepeatedMeasuresTwoWayAnovaGroupOption] = []
    for group_index, group in enumerate(resolved):
        by_title = {data.columns[index].title: index for index in group.column_indices}
        if set(by_title) != set(factor_b_levels):
            raise RepeatedMeasuresTwoWayAnovaInputError(
                "All Factor A groups must contain the same Factor B levels."
            )
        groups.append(
            RepeatedMeasuresTwoWayAnovaGroupOption(
                factor_a_index=group_index,
                title=group.title,
                column_indices=[by_title[level] for level in factor_b_levels],
            )
        )
    return groups, factor_a_levels, factor_b_levels


def _empty_sphericity(note: str) -> RepeatedMeasuresTwoWayAnovaSphericity:
    return RepeatedMeasuresTwoWayAnovaSphericity(available=False, note=note)


def _corrected_p(
    f_value: float | None, epsilon: float | None, df1: float, df2: float
) -> float | None:
    if f_value is None or epsilon is None or df1 <= 0.0 or df2 <= 0.0:
        return None
    if not math.isfinite(f_value):
        return None
    return _clamped_probability(float(stats.f.sf(f_value, epsilon * df1, epsilon * df2)))


def _correction(
    epsilon: float | None,
    *,
    df_b: int,
    df_ab: int,
    df_err: int,
    f_b: float | None,
    f_ab: float | None,
) -> RepeatedMeasuresTwoWayAnovaSphericityCorrection:
    if epsilon is None:
        return RepeatedMeasuresTwoWayAnovaSphericityCorrection()
    return RepeatedMeasuresTwoWayAnovaSphericityCorrection(
        epsilon=_finite_or_none(epsilon),
        df2=_finite_or_none(epsilon * df_err),
        factor_b_df1=_finite_or_none(epsilon * df_b),
        factor_b_p_value=_corrected_p(f_b, epsilon, float(df_b), float(df_err)),
        interaction_df1=_finite_or_none(epsilon * df_ab),
        interaction_p_value=_corrected_p(f_ab, epsilon, float(df_ab), float(df_err)),
    )


def _sphericity(
    scaled_groups: list[np.ndarray],
    *,
    a: int,
    b: int,
    n_total: int,
    df_b: int,
    df_ab: int,
    df_err: int,
    f_b: float | None,
    p_b: float | None,
    f_ab: float | None,
    p_ab: float | None,
    error_zero_within: bool,
) -> RepeatedMeasuresTwoWayAnovaSphericity:
    if b == 2:
        correction = RepeatedMeasuresTwoWayAnovaSphericityCorrection(
            epsilon=1.0,
            df2=float(df_err),
            factor_b_df1=float(df_b),
            factor_b_p_value=_clamped_probability(p_b),
            interaction_df1=float(df_ab),
            interaction_p_value=_clamped_probability(p_ab),
        )
        return RepeatedMeasuresTwoWayAnovaSphericity(
            available=True,
            mauchly_available=False,
            greenhouse_geisser=correction.model_copy(deep=True),
            huynh_feldt=correction,
            note=(
                "Mauchly's test is not applicable with two conditions; "
                "sphericity holds automatically."
            ),
        )
    def singular() -> RepeatedMeasuresTwoWayAnovaSphericity:
        return _empty_sphericity(
            "Contrast covariance matrix is singular; sphericity diagnostics are not computable."
        )

    dfw = n_total - a
    if dfw < b or dfw <= 0:
        return _empty_sphericity(
            "More error degrees of freedom than conditions are required for sphericity diagnostics."
        )
    if error_zero_within:
        return singular()

    covariance_sum = np.zeros((b, b), dtype=float)
    for group_values in scaled_groups:
        n_g = int(group_values.shape[0])
        if n_g >= 2:
            covariance_sum += (n_g - 1) * np.cov(group_values, rowvar=False, ddof=1)
    covariance = covariance_sum / dfw

    base = np.eye(b)[:, 1:] - np.eye(b)[:, :1]
    contrast, triangular = np.linalg.qr(base, mode="reduced")
    diagonal = np.abs(np.diag(triangular))
    if (
        not np.all(np.isfinite(contrast))
        or not np.all(np.isfinite(diagonal))
        or diagonal.min() <= diagonal.max() * _ERROR_TOLERANCE
    ):
        return singular()
    p = b - 1
    contrast_cov = contrast.T @ covariance @ contrast
    contrast_cov = (contrast_cov + contrast_cov.T) / 2.0
    if not np.all(np.isfinite(contrast_cov)):
        return singular()
    try:
        raw_eigenvalues = np.linalg.eigvalsh(contrast_cov)
    except np.linalg.LinAlgError:
        return singular()
    if not np.all(np.isfinite(raw_eigenvalues)):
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
    denominator = p * (dfw - p * gg)
    if denominator <= 0.0:
        return _empty_sphericity("Huynh-Feldt epsilon is not computable for these data.")
    hf = min(1.0, (n_total * p * gg - 2.0) / denominator)
    if not math.isfinite(hf):
        return _empty_sphericity("Huynh-Feldt epsilon is not computable for these data.")

    log_w = float(np.log(determinant)) - p * math.log(trace / p)
    mauchly_w: float | None = None
    mauchly_p: float | None = None
    if math.isfinite(log_w):
        w_value = math.exp(log_w)
        if math.isfinite(w_value):
            mauchly_w = w_value
        n_df = dfw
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
                * (2.0 * p**3 + 6.0 * p**2 + 3.0 * b + 2.0)
                / (288.0 * (n_df * p * rho) ** 2)
            )
            mauchly_p = _clamped_probability(p1 + w2 * (p2 - p1))
    mauchly_available = mauchly_w is not None and mauchly_p is not None
    note = None
    if not mauchly_available:
        note = "Mauchly's test was not computable, but epsilon estimates were computed."
    return RepeatedMeasuresTwoWayAnovaSphericity(
        available=True,
        mauchly_available=mauchly_available,
        mauchly_w=_finite_or_none(mauchly_w),
        mauchly_df=(p * (p + 1) // 2 - 1) if mauchly_available else None,
        mauchly_p_value=mauchly_p,
        greenhouse_geisser=_correction(
            gg, df_b=df_b, df_ab=df_ab, df_err=df_err, f_b=f_b, f_ab=f_ab
        ),
        huynh_feldt=_correction(hf, df_b=df_b, df_ab=df_ab, df_err=df_err, f_b=f_b, f_ab=f_ab),
        note=note,
    )


def compute_repeated_measures_two_way_anova(
    data: RepeatedMeasuresTwoWayAnovaInput, params: RepeatedMeasuresTwoWayAnovaParams
) -> RepeatedMeasuresTwoWayAnovaResult:
    """Run mixed repeated-measures two-way ANOVA on grouped columns."""
    groups, factor_a_levels, factor_b_levels = _resolve_design(data)
    a = len(factor_a_levels)
    b = len(factor_b_levels)
    num_rows = len(data.rows)

    parsed_groups: list[list[ParsedColumn]] = [
        [parse_numeric_column(data.rows, column_index) for column_index in group.column_indices]
        for group in groups
    ]

    raw_rows_by_group: list[list[list[float]]] = []
    cell_missing: list[list[int]] = []
    cell_non_numeric: list[list[int]] = []
    group_rows: list[RepeatedMeasuresTwoWayAnovaRowsGroup] = []
    total_excluded = 0
    total_missing_cells = 0
    total_non_numeric_cells = 0
    for group, parsed in zip(groups, parsed_groups, strict=True):
        value_maps = [dict(zip(item.row_indices, item.values, strict=True)) for item in parsed]
        used_rows: list[int] = []
        group_excluded = 0
        group_missing_cells = 0
        group_non_numeric_cells = 0
        for row_index in range(num_rows):
            if all(row_index in value_map for value_map in value_maps):
                used_rows.append(row_index)
                continue
            group_excluded += 1
            row = data.rows[row_index]
            for column_index in group.column_indices:
                raw = row[column_index] if column_index < len(row) else None
                status = _cell_status(raw)
                if status == "missing":
                    group_missing_cells += 1
                elif status == "non_numeric":
                    group_non_numeric_cells += 1
        if not used_rows:
            raise RepeatedMeasuresTwoWayAnovaInputError(
                f"Factor A group '{group.title}' has no complete subjects across the "
                "Factor B levels."
            )
        raw_rows_by_group.append(
            [[float(value_maps[j][row_index]) for j in range(b)] for row_index in used_rows]
        )
        cell_missing.append([item.missing for item in parsed])
        cell_non_numeric.append([item.non_numeric for item in parsed])
        group_rows.append(
            RepeatedMeasuresTwoWayAnovaRowsGroup(
                factor_a_index=group.factor_a_index,
                title=group.title,
                total_rows=num_rows,
                subjects_used=len(used_rows),
                excluded_rows=group_excluded,
                excluded_missing_cells=group_missing_cells,
                excluded_non_numeric_cells=group_non_numeric_cells,
            )
        )
        total_excluded += group_excluded
        total_missing_cells += group_missing_cells
        total_non_numeric_cells += group_non_numeric_cells

    all_values = [value for rows in raw_rows_by_group for row in rows for value in row]
    max_absolute = max([abs(value) for value in all_values] + [0.0])
    scale = power_of_two_scale(max_absolute)
    scaled_groups = [np.asarray(rows, dtype=float) / scale for rows in raw_rows_by_group]
    group_sizes = [int(values.shape[0]) for values in scaled_groups]
    n_total = sum(group_sizes)

    all_y = np.vstack(scaled_groups)
    grand_mean = float(np.mean(all_y))
    group_means = [float(np.mean(values)) for values in scaled_groups]
    b_means = np.mean(all_y, axis=0)
    cell_means = [np.mean(values, axis=0) for values in scaled_groups]

    ss_total = float(np.sum((all_y - grand_mean) ** 2))
    ss_a = float(
        sum(
            b * n_g * (group_mean - grand_mean) ** 2
            for n_g, group_mean in zip(group_sizes, group_means, strict=True)
        )
    )
    ss_subj_a = float(
        sum(
            b * float(np.sum((np.mean(values, axis=1) - group_mean) ** 2))
            for values, group_mean in zip(scaled_groups, group_means, strict=True)
        )
    )
    ss_b = float(n_total * np.sum((b_means - grand_mean) ** 2))
    ss_ab = float(
        sum(
            n_g * float(np.sum((cell_mean - group_mean - b_means + grand_mean) ** 2))
            for n_g, cell_mean, group_mean in zip(group_sizes, cell_means, group_means, strict=True)
        )
    )
    residual_blocks: list[np.ndarray] = []
    for values, cell_mean, group_mean in zip(scaled_groups, cell_means, group_means, strict=True):
        subject_means = np.mean(values, axis=1)
        residual = values - subject_means[:, None] - cell_mean[None, :] + group_mean
        residual_blocks.append(residual)
    ss_error = float(sum(float(np.sum(block**2)) for block in residual_blocks))

    df_a = a - 1
    df_subj_a = max(n_total - a, 0)
    df_b = b - 1
    df_ab = (a - 1) * (b - 1)
    df_error = max(n_total - a, 0) * (b - 1)
    df_total = n_total * b - 1

    tolerance = _ERROR_TOLERANCE * ss_total
    error_zero_between = n_total - a >= 1 and ss_subj_a <= tolerance
    error_zero_within = n_total - a >= 1 and ss_error <= tolerance
    if error_zero_between:
        ss_subj_a = 0.0
    if error_zero_within:
        ss_error = 0.0
        for block in residual_blocks:
            block[...] = 0.0

    ms_a = ss_a / df_a if df_a > 0 else None
    ms_subj_a = ss_subj_a / df_subj_a if df_subj_a > 0 else None
    ms_b = ss_b / df_b if df_b > 0 else None
    ms_ab = ss_ab / df_ab if df_ab > 0 else None
    ms_error = ss_error / df_error if df_error > 0 else None

    note_a: str | None = None
    note_within: str | None = None
    if n_total - a <= 0:
        note_a = (
            "More complete subjects than Factor A groups are required for the between-subjects test"
        )
        note_within = (
            "More complete subjects than Factor A groups are required for within-subjects tests"
        )
    else:
        if error_zero_between:
            note_a = "Between-subjects error variance is zero; F is undefined"
        if error_zero_within:
            note_within = "Within-subject error variance is zero; F is undefined"

    def f_test(
        ms_effect: float | None,
        ms_error_value: float | None,
        df_effect: int,
        df_error: int,
    ) -> tuple[float | None, float | None]:
        if (
            ms_effect is None
            or ms_error_value is None
            or ms_error_value <= 0.0
            or df_effect <= 0
            or df_error <= 0
        ):
            return None, None
        candidate_f = ms_effect / ms_error_value
        candidate_p = float(stats.f.sf(candidate_f, df_effect, df_error))
        if not (math.isfinite(candidate_f) and math.isfinite(candidate_p)):
            return None, None
        return candidate_f, _clamped_probability(candidate_p)

    f_a: float | None = None
    p_a: float | None = None
    if note_a is None:
        f_a, p_a = f_test(ms_a, ms_subj_a, df_a, df_subj_a)
        if f_a is None or p_a is None:
            note_a = "Between-subjects error variance is zero; F is undefined"
    f_b: float | None = None
    p_b: float | None = None
    f_ab: float | None = None
    p_ab: float | None = None
    if note_within is None:
        f_b, p_b = f_test(ms_b, ms_error, df_b, df_error)
        f_ab, p_ab = f_test(ms_ab, ms_error, df_ab, df_error)
        if f_b is None or p_b is None or f_ab is None or p_ab is None:
            note_within = "Within-subject error variance is zero; F is undefined"
            f_b = p_b = f_ab = p_ab = None

    available_a = f_a is not None and p_a is not None
    available_b = f_b is not None and p_b is not None
    available_ab = f_ab is not None and p_ab is not None

    def partial_eta(ss_effect: float, ss_error_value: float, available: bool) -> float | None:
        if not available:
            return None
        denominator = ss_effect + ss_error_value
        if not math.isfinite(denominator) or denominator <= 0.0:
            return None
        return _finite_or_none(ss_effect / denominator)

    scale_squared = scale * scale
    effects = [
        RepeatedMeasuresTwoWayAnovaEffect(
            source="Factor A (between subjects)",
            stratum="Between subjects",
            ss=_finite_or_none(ss_a * scale_squared),
            df=df_a,
            ms=_finite_or_none(ms_a * scale_squared) if ms_a is not None else None,
            statistic=_finite_or_none(f_a),
            p_value=p_a,
            partial_eta_squared=partial_eta(ss_a, ss_subj_a, available_a),
            note=note_a,
        ),
        RepeatedMeasuresTwoWayAnovaEffect(
            source="Error (Subjects within A)",
            stratum="Between subjects",
            ss=_finite_or_none(ss_subj_a * scale_squared),
            df=df_subj_a,
            ms=_finite_or_none(ms_subj_a * scale_squared) if ms_subj_a is not None else None,
        ),
        RepeatedMeasuresTwoWayAnovaEffect(
            source="Factor B (within subjects)",
            stratum="Within subjects",
            ss=_finite_or_none(ss_b * scale_squared),
            df=df_b,
            ms=_finite_or_none(ms_b * scale_squared) if ms_b is not None else None,
            statistic=_finite_or_none(f_b),
            p_value=p_b,
            partial_eta_squared=partial_eta(ss_b, ss_error, available_b),
            note=note_within,
        ),
        RepeatedMeasuresTwoWayAnovaEffect(
            source="A x B interaction",
            stratum="Within subjects",
            ss=_finite_or_none(ss_ab * scale_squared),
            df=df_ab,
            ms=_finite_or_none(ms_ab * scale_squared) if ms_ab is not None else None,
            statistic=_finite_or_none(f_ab),
            p_value=p_ab,
            partial_eta_squared=partial_eta(ss_ab, ss_error, available_ab),
            note=note_within,
        ),
        RepeatedMeasuresTwoWayAnovaEffect(
            source="Error (B x Subjects within A)",
            stratum="Within subjects",
            ss=_finite_or_none(ss_error * scale_squared),
            df=df_error,
            ms=_finite_or_none(ms_error * scale_squared) if ms_error is not None else None,
        ),
        RepeatedMeasuresTwoWayAnovaEffect(
            source="Total",
            stratum="Total",
            ss=_finite_or_none(ss_total * scale_squared),
            df=df_total,
        ),
    ]

    cell_summaries: list[RepeatedMeasuresTwoWayAnovaCellSummary] = []
    for group_index, group in enumerate(groups):
        scaled_values = scaled_groups[group_index]
        n_g = int(scaled_values.shape[0])
        for b_index, level in enumerate(factor_b_levels):
            column_values = scaled_values[:, b_index]
            notes: list[str] = []
            if cell_non_numeric[group_index][b_index]:
                notes.append(
                    f"{cell_non_numeric[group_index][b_index]} non-numeric or "
                    "non-finite cell(s) were ignored."
                )
            cell_summaries.append(
                RepeatedMeasuresTwoWayAnovaCellSummary(
                    factor_a_index=group_index,
                    factor_a_level=group.title,
                    factor_b_index=b_index,
                    factor_b_level=level,
                    n=n_g,
                    missing=cell_missing[group_index][b_index],
                    non_numeric=cell_non_numeric[group_index][b_index],
                    mean=(
                        _finite_or_none(float(np.mean(column_values)) * scale) if n_g >= 1 else None
                    ),
                    sd=(
                        _finite_or_none(float(np.std(column_values, ddof=1)) * scale)
                        if n_g >= 2
                        else None
                    ),
                    notes=notes,
                )
            )

    residual_values = (
        np.concatenate([block.ravel() for block in residual_blocks])
        if residual_blocks
        else np.zeros(0, dtype=float)
    )
    residual_normality: NormalityTest = shapiro_wilk(residual_values)
    sphericity = _sphericity(
        scaled_groups,
        a=a,
        b=b,
        n_total=n_total,
        df_b=df_b,
        df_ab=df_ab,
        df_err=df_error,
        f_b=f_b,
        p_b=p_b,
        f_ab=f_ab,
        p_ab=p_ab,
        error_zero_within=error_zero_within,
    )

    result = RepeatedMeasuresTwoWayAnovaResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        factor_a_levels=factor_a_levels,
        factor_b_levels=factor_b_levels,
        groups=groups,
        rows=RepeatedMeasuresTwoWayAnovaRows(
            total_rows=num_rows,
            subjects_used=n_total,
            excluded_rows=total_excluded,
            excluded_missing_cells=total_missing_cells,
            excluded_non_numeric_cells=total_non_numeric_cells,
            groups=group_rows,
        ),
        factor_a_means=[_finite_or_none(value * scale) for value in group_means],
        factor_b_means=[_finite_or_none(float(value) * scale) for value in b_means],
        cell_summaries=cell_summaries,
        effects=effects,
        residual_normality=residual_normality,
        sphericity=sphericity,
        checks=[],
        summary="",
    )
    result.checks = build_checks(result)
    result.summary = summarize_repeated_measures_two_way_anova(result)
    return result
