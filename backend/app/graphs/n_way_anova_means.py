"""Plotly figure builder for N-way ANOVA model-adjusted means with CIs."""

from __future__ import annotations

import math
from typing import Any

import plotly.graph_objects as go

from app.graphs.brackets import MAX_BRACKETS, stars_for_p_value
from app.graphs.common import (
    category_layout,
    escape_text,
    serialize_figure,
)
from app.graphs.models import GraphInputError, SignificanceBracket
from app.graphs.n_way_anova_means_models import (
    NWayAnovaMeansGraphParams,
    NWayAnovaMeansGraphResult,
)
from app.graphs.significance import render_significance_brackets
from app.stats.n_way_anova_comparisons_models import (
    NWayAnovaComparison,
    NWayAnovaComparisonRequest,
    NWayAnovaComparisonsResult,
)
from app.stats.n_way_anova_means_models import NWayAnovaAdjustedMean, NWayAnovaMeansResult

__all__ = ["compute_n_way_anova_means_graph"]


def _point_values(mean: NWayAnovaAdjustedMean) -> tuple[float, float, float] | None:
    if (
        not mean.available
        or mean.estimate is None
        or mean.ci_lower is None
        or mean.ci_upper is None
    ):
        return None
    estimate = float(mean.estimate)
    lower = float(mean.ci_lower)
    upper = float(mean.ci_upper)
    if not (math.isfinite(estimate) and math.isfinite(lower) and math.isfinite(upper)):
        return None
    return estimate, lower, upper


def _combined_position(
    comparison: NWayAnovaComparison,
    level_indices: list[int],
    plotted_margin: list[int],
    positions: dict[tuple[int, ...], int],
) -> int | None:
    levels = dict(zip(comparison.margin, level_indices, strict=True))
    levels.update(zip(comparison.by, comparison.by_level_indices, strict=True))
    if any(position not in levels for position in plotted_margin):
        return None
    return positions.get(tuple(levels[position] for position in plotted_margin))


def _bracket_list(
    comparisons: NWayAnovaComparisonsResult,
    plotted_margin: list[int],
    positions: dict[tuple[int, ...], int],
    params: NWayAnovaMeansGraphParams,
    notes: list[str],
) -> list[SignificanceBracket]:
    brackets: list[SignificanceBracket] = []
    unavailable = 0
    skipped = 0
    any_available = False
    met_alpha = False
    for comparison in comparisons.comparisons:
        if not comparison.available:
            unavailable += 1
            continue
        any_available = True
        p_value = comparison.p_value_adjusted
        if p_value is None or not math.isfinite(p_value):
            unavailable += 1
            continue
        if params.only_significant_brackets and p_value >= params.alpha:
            continue
        met_alpha = True
        first = _combined_position(
            comparison, comparison.margin_level_indices_a, plotted_margin, positions
        )
        second = _combined_position(
            comparison, comparison.margin_level_indices_b, plotted_margin, positions
        )
        if first is None or second is None:
            skipped += 1
            continue
        brackets.append(
            SignificanceBracket(
                group_a_index=first,
                group_b_index=second,
                label=stars_for_p_value(p_value, params.alpha),
                p_value=p_value,
            )
        )
    if len(brackets) > MAX_BRACKETS:
        raise GraphInputError(
            f"Comparison brackets produce more than {MAX_BRACKETS} brackets. "
            "Select only significant brackets, a smaller margin, or simple-effect by groups."
        )
    if unavailable:
        notes.append(
            f"{unavailable} unavailable comparison(s) were skipped for significance brackets."
        )
    if skipped:
        notes.append(
            f"{skipped} comparison(s) were skipped because an adjusted mean was not plotted."
        )
    if not brackets and params.only_significant_brackets and any_available and not met_alpha:
        notes.append(
            f"No Holm-adjusted comparison met alpha {params.alpha:g}, so no brackets were drawn."
        )
    return brackets


def compute_n_way_anova_means_graph(
    analysis: NWayAnovaMeansResult,
    params: NWayAnovaMeansGraphParams,
    *,
    comparisons: NWayAnovaComparisonsResult | None = None,
) -> NWayAnovaMeansGraphResult:
    """Build a point-and-error plot of adjusted means with optional Holm brackets."""
    style = params.style
    notes: list[str] = []
    plottable: list[tuple[NWayAnovaAdjustedMean, tuple[float, float, float]]] = []
    selected_count = 0
    for mean in analysis.means:
        if mean.margin_index != 0:
            continue
        selected_count += 1
        values = _point_values(mean)
        if values is not None:
            plottable.append((mean, values))
    unavailable = selected_count - len(plottable)
    if unavailable:
        notes.append(f"{unavailable} non-estimable adjusted mean(s) were not plotted.")
    if not plottable:
        notes.append("No model-adjusted means could be plotted for the selected margin.")

    positions: dict[tuple[int, ...], int] = {}
    categories: list[str] = []
    for index, (mean, _values) in enumerate(plottable):
        positions[tuple(mean.level_indices)] = index
        categories.append(" / ".join(mean.levels))

    plotted_margin = list(params.analysis.margins[0])
    brackets: list[SignificanceBracket] = []
    if params.show_comparison_brackets:
        if comparisons is None:
            raise GraphInputError("Comparison brackets require the comparison analysis result.")
        expected_request = NWayAnovaComparisonRequest(
            margin=[position for position in plotted_margin if position not in params.bracket_by],
            by=list(params.bracket_by),
        )
        if comparisons.params.requests != [expected_request]:
            raise GraphInputError(
                "Comparison brackets must use the plotted margin and the selected by factors."
            )
        brackets = _bracket_list(comparisons, plotted_margin, positions, params, notes)

    figure = go.Figure()
    bracket_render = None
    if plottable:
        estimates = [values[0] for _mean, values in plottable]
        ci_lowers = [values[1] for _mean, values in plottable]
        ci_uppers = [values[2] for _mean, values in plottable]
        upper_errors = [
            upper - estimate for upper, estimate in zip(ci_uppers, estimates, strict=True)
        ]
        lower_errors = [
            estimate - lower for estimate, lower in zip(estimates, ci_lowers, strict=True)
        ]
        confidence_percent = f"{float(params.analysis.confidence_level) * 100:g}%"
        figure.add_trace(
            go.Scatter(
                x=[float(index) for index in range(len(plottable))],
                y=estimates,
                mode="markers",
                showlegend=False,
                marker={
                    "color": style.color,
                    "symbol": style.point_shape,
                    "size": style.point_size,
                },
                error_y={
                    "type": "data",
                    "symmetric": False,
                    "array": upper_errors,
                    "arrayminus": lower_errors,
                    "color": style.color,
                    "thickness": 1.5,
                    "width": 4,
                },
                customdata=[
                    [escape_text(category), lower, upper]
                    for category, lower, upper in zip(categories, ci_lowers, ci_uppers, strict=True)
                ],
                hovertemplate=(
                    f"%{{customdata[0]}}<br>Adjusted mean: %{{y:.4g}}"
                    f"<br>{confidence_percent} CI: [%{{customdata[1]:.4g}}, "
                    "%{customdata[2]:.4g}]<extra></extra>"
                ),
            )
        )
        if brackets:
            bracket_tops: list[float | None] = list(ci_uppers)
            bracket_mins: list[float | None] = list(ci_lowers)
            bracket_render = render_significance_brackets(
                brackets,
                categories,
                bracket_tops,
                style,
                mins=bracket_mins,
                graph_label="N-way ANOVA adjusted-means graph",
            )
            notes.extend(bracket_render.notes)

    shapes = bracket_render.shapes if bracket_render is not None else None
    annotations = bracket_render.annotations if bracket_render is not None else None
    layout: dict[str, Any] = category_layout(
        style,
        categories,
        shapes=shapes or None,
        annotations=annotations or None,
    )
    if bracket_render is not None and bracket_render.y_range is not None:
        layout["yaxis"]["range"] = [bracket_render.y_range[0], bracket_render.y_range[1]]
    payload = serialize_figure(figure, layout)
    margin_source = " x ".join(
        analysis.factors[position].column for position in params.analysis.margins[0]
    )
    return NWayAnovaMeansGraphResult(
        table_id=analysis.table_id,
        table_name=analysis.table_name,
        kind=analysis.kind,
        params=params,
        response_title=analysis.response_title,
        factors=analysis.factors,
        margin_source=margin_source,
        categories=categories,
        figure=payload,
        brackets=brackets,
        notes=notes,
    )
