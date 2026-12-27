"""Plotly figure builder for pie and donut graphs of parts-of-whole slices."""

from __future__ import annotations

import plotly.graph_objects as go

from app.graphs.common import escape_text, serialize_figure, style_layout
from app.graphs.pie_models import (
    MAX_PIE_SERIES_COLORS,
    PieGraphParams,
    PieGraphResult,
)
from app.stats.parts_of_whole_models import PartsOfWholeResult

__all__ = ["compute_pie_graph"]


def compute_pie_graph(analysis: PartsOfWholeResult, params: PieGraphParams) -> PieGraphResult:
    """Build a pie or donut figure from the validated parts-of-whole analysis."""
    style = params.style
    notes = list(analysis.notes)
    if not analysis.available or not analysis.slices:
        notes.append("The table has no non-zero slices to plot.")
    if len(analysis.slices) > MAX_PIE_SERIES_COLORS:
        notes.append(
            f"This table has {len(analysis.slices)} slices. The graph shows all of them, "
            f"but the color list covers only the first {MAX_PIE_SERIES_COLORS} slices, "
            "so later slices repeat colors."
        )

    figure = go.Figure()
    if analysis.available and analysis.slices:
        labels = [escape_text(slice_.label) for slice_ in analysis.slices]
        values = [slice_.value for slice_ in analysis.slices]
        colors = [
            style.series_colors[index % len(style.series_colors)] for index in range(len(values))
        ]
        hole = params.hole if params.graph_type == "donut" else 0.0
        figure.add_trace(
            go.Pie(
                labels=labels,
                values=values,
                hole=hole,
                sort=False,
                direction="clockwise",
                textinfo="label+percent" if params.show_labels else "none",
                marker={"colors": colors},
                hovertemplate="%{label}<br>Value: %{value}<br>Percent: %{percent}<extra></extra>",
            )
        )

    layout = style_layout(style, showlegend=params.show_legend and bool(analysis.slices))
    payload = serialize_figure(figure, layout)
    return PieGraphResult(
        table_id=analysis.table_id,
        table_name=analysis.table_name,
        kind=analysis.kind,
        params=params,
        figure=payload,
        labels=[slice_.label for slice_ in analysis.slices],
        values=[slice_.value for slice_ in analysis.slices],
        notes=notes,
    )
