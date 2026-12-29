"""N-way ANOVA on Multiple variables tables.

The first factor order is the order of the selected factor columns. The model
contains all interactions and uses Type I sequential sums of squares, matching
base R ``aov(y ~ F1 * F2 * ...)``.
"""

from __future__ import annotations

import math

import numpy as np
from scipy import stats

from app.stats.common import bartlett_homogeneity, shapiro_wilk
from app.stats.n_way_anova_checks import build_checks
from app.stats.n_way_anova_design import term_factor_indices
from app.stats.n_way_anova_fit import fit_n_way_anova, prepare_n_way_anova
from app.stats.n_way_anova_models import (
    NWayAnovaCellSummary,
    NWayAnovaColumn,
    NWayAnovaEffect,
    NWayAnovaFactor,
    NWayAnovaInput,
    NWayAnovaInputError,
    NWayAnovaParams,
    NWayAnovaResult,
)
from app.stats.n_way_anova_summary import summarize_n_way_anova

__all__ = [
    "NWayAnovaCellSummary",
    "NWayAnovaColumn",
    "NWayAnovaEffect",
    "NWayAnovaFactor",
    "NWayAnovaInput",
    "NWayAnovaInputError",
    "NWayAnovaParams",
    "NWayAnovaResult",
    "compute_n_way_anova",
]


def _finite_or_none(value: float | None) -> float | None:
    if value is None:
        return None
    return value if math.isfinite(value) else None


def compute_n_way_anova(data: NWayAnovaInput, params: NWayAnovaParams) -> NWayAnovaResult:
    prepared = prepare_n_way_anova(data, params.response_column, params.factor_columns)
    fit = fit_n_way_anova(prepared)
    factor_indices = prepared.factor_indices
    factor_titles = prepared.factor_titles
    factor_count = len(factor_indices)
    factor_rows = prepared.factor_rows
    scaled_values = prepared.scaled_values
    cells = prepared.cells
    scale = prepared.scale
    df_resid = fit.df_resid
    sse_resid = fit.sse_resid
    ms_resid = fit.ms_resid

    def f_and_p(ms_effect: float | None, df: int) -> tuple[float | None, float | None]:
        if ms_effect is None or ms_resid is None or ms_resid <= 0.0 or df <= 0 or df_resid <= 0:
            return None, None
        f_value = ms_effect / ms_resid
        p_value = float(stats.f.sf(f_value, df, df_resid))
        return _finite_or_none(f_value), _finite_or_none(p_value)

    def partial_eta(ss: float, df: int) -> float | None:
        if df <= 0 or df_resid <= 0:
            return None
        denominator = ss + sse_resid
        if denominator <= 0.0:
            return None
        return _finite_or_none(ss / denominator)

    effects: list[NWayAnovaEffect] = []
    for term, (ss_term, df_term) in zip(
        term_factor_indices(factor_count), fit.sequential, strict=True
    ):
        ms_term = ss_term / df_term if df_term > 0 else None
        f_value, p_value = f_and_p(ms_term, df_term)
        effects.append(
            NWayAnovaEffect(
                source=" x ".join(factor_titles[index] for index in term),
                factor_indices=list(term),
                ss=_finite_or_none(ss_term * scale * scale),
                df=float(df_term),
                ms=_finite_or_none(ms_term * scale * scale) if ms_term is not None else None,
                statistic=f_value,
                p_value=p_value,
                partial_eta_squared=partial_eta(ss_term, df_term),
            )
        )
    effects.append(
        NWayAnovaEffect(
            source="Residual",
            ss=_finite_or_none(sse_resid * scale * scale),
            df=float(df_resid),
            ms=_finite_or_none(ms_resid * scale * scale) if ms_resid is not None else None,
        )
    )
    effects.append(
        NWayAnovaEffect(
            source="Total",
            ss=_finite_or_none(fit.sse_total * scale * scale),
            df=float(fit.df_total),
        )
    )

    factors: list[NWayAnovaFactor] = []
    for factor_position, (levels, title, column_index) in enumerate(
        zip(prepared.level_lists, factor_titles, factor_indices, strict=True)
    ):
        means: list[float | None] = []
        for level_index in range(len(levels)):
            values = [
                scaled
                for scaled, factor_row in zip(scaled_values, factor_rows, strict=True)
                if factor_row[factor_position] == level_index
            ]
            means.append(_finite_or_none(float(np.mean(values)) * scale))
        factors.append(
            NWayAnovaFactor(
                column_index=column_index,
                column=title,
                levels=levels,
                means=means,
            )
        )

    cell_summaries: list[NWayAnovaCellSummary] = []
    for key in sorted(cells):
        values = cells[key]
        sample_count = len(values)
        cell_summaries.append(
            NWayAnovaCellSummary(
                level_indices=list(key),
                levels=[
                    prepared.level_lists[position][index] for position, index in enumerate(key)
                ],
                n=sample_count,
                mean=_finite_or_none(float(np.mean(values)) * scale),
                sd=(
                    _finite_or_none(float(np.std(values, ddof=1)) * scale)
                    if sample_count >= 2
                    else None
                ),
            )
        )

    residual_normality = shapiro_wilk(fit.residuals)
    cell_arrays = [np.asarray(cells[key], dtype=float) for key in sorted(cells)]
    homogeneity = bartlett_homogeneity(cell_arrays)

    result = NWayAnovaResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        response_column=prepared.response_index,
        response_title=prepared.response_title,
        factors=factors,
        n_rows_used=prepared.n_rows_used,
        n_rows_excluded=prepared.n_rows_excluded,
        cell_summaries=cell_summaries,
        effects=effects,
        residual_normality=residual_normality,
        homogeneity=homogeneity,
        checks=[],
        summary="",
    )
    result.checks = build_checks(result)
    result.summary = summarize_n_way_anova(result)
    return result
