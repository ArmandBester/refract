"""Model-adjusted means with confidence intervals after N-way ANOVA.

The estimates use proportional weights, matching R ``emmeans(..., weights =
"proportional")`` for a full factorial linear model. Each adjusted mean is a
weighted average of observed cell means. The weights are the observed marginal
frequencies of the factors not in the requested margin. Standard errors use the
pooled residual mean square and the independent cell-mean variances.
"""

from __future__ import annotations

import math
from itertools import product

from scipy import stats

from app.stats.n_way_anova_fit import fit_n_way_anova, prepare_n_way_anova
from app.stats.n_way_anova_means_checks import build_means_checks
from app.stats.n_way_anova_means_core import (
    calculate_adjusted_mean,
    complement_counts,
    finite_or_none,
    validate_margins,
)
from app.stats.n_way_anova_means_models import (
    NWayAnovaAdjustedMean,
    NWayAnovaMeansFactor,
    NWayAnovaMeansInputError,
    NWayAnovaMeansParams,
    NWayAnovaMeansResult,
)
from app.stats.n_way_anova_means_summary import summarize_n_way_anova_means
from app.stats.n_way_anova_models import NWayAnovaInput

__all__ = [
    "NWayAnovaAdjustedMean",
    "NWayAnovaMeansFactor",
    "NWayAnovaMeansInputError",
    "NWayAnovaMeansParams",
    "NWayAnovaMeansResult",
    "compute_n_way_anova_means",
]


def compute_n_way_anova_means(
    data: NWayAnovaInput, params: NWayAnovaMeansParams
) -> NWayAnovaMeansResult:
    prepared = prepare_n_way_anova(data, params.response_column, params.factor_columns)
    validate_margins(params.margins, len(prepared.factor_indices))
    fit = fit_n_way_anova(prepared)
    scale = prepared.scale
    df_resid = fit.df_resid
    ms_resid = fit.ms_resid

    factors = [
        NWayAnovaMeansFactor(
            column_index=column_index,
            column=title,
            levels=levels,
        )
        for column_index, title, levels in zip(
            prepared.factor_indices,
            prepared.factor_titles,
            prepared.level_lists,
            strict=True,
        )
    ]

    means: list[NWayAnovaAdjustedMean] = []
    for margin_index, margin in enumerate(params.margins):
        complement, counts = complement_counts(len(prepared.factor_indices), margin, prepared.cells)
        source = " x ".join(prepared.factor_titles[position] for position in margin)
        margin_level_ranges = [range(len(prepared.level_lists[position])) for position in margin]
        for margin_levels in product(*margin_level_ranges):
            level_indices = list(margin_levels)
            level_names = [
                prepared.level_lists[position][level]
                for position, level in zip(margin, margin_levels, strict=True)
            ]
            calculation = calculate_adjusted_mean(
                prepared,
                margin,
                margin_levels,
                complement,
                counts,
                df_resid,
                ms_resid,
            )
            if not calculation.available:
                means.append(
                    NWayAnovaAdjustedMean(
                        margin_index=margin_index,
                        source=source,
                        factor_indices=list(margin),
                        level_indices=level_indices,
                        levels=level_names,
                        available=False,
                        note=calculation.note,
                    )
                )
                continue
            assert calculation.estimate_scaled is not None
            assert calculation.variance_factor is not None
            assert ms_resid is not None
            standard_error_scaled = math.sqrt(ms_resid * calculation.variance_factor)
            estimate = calculation.estimate_scaled * scale
            standard_error = standard_error_scaled * scale
            t_critical = float(stats.t.ppf(1.0 - (1.0 - params.confidence_level) / 2.0, df_resid))
            ci_lower = estimate - t_critical * standard_error
            ci_upper = estimate + t_critical * standard_error
            means.append(
                NWayAnovaAdjustedMean(
                    margin_index=margin_index,
                    source=source,
                    factor_indices=list(margin),
                    level_indices=level_indices,
                    levels=level_names,
                    available=True,
                    estimate=finite_or_none(estimate),
                    standard_error=finite_or_none(standard_error),
                    df=float(df_resid),
                    ci_lower=finite_or_none(ci_lower),
                    ci_upper=finite_or_none(ci_upper),
                )
            )

    residual_ms = finite_or_none(ms_resid * scale * scale) if ms_resid is not None else None
    result = NWayAnovaMeansResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        response_column=prepared.response_index,
        response_title=prepared.response_title,
        factors=factors,
        n_rows_used=prepared.n_rows_used,
        n_rows_excluded=prepared.n_rows_excluded,
        residual_df=float(df_resid),
        residual_ms=residual_ms,
        means=means,
        checks=[],
        summary="",
    )
    result.checks = build_means_checks(result)
    result.summary = summarize_n_way_anova_means(result)
    return result
