"""Plotly figure builder for the contingency count graph."""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go

from app.graphs.common import category_layout, escape_text, serialize_figure
from app.graphs.contingency_models import (
    ContingencyGraphParams,
    ContingencyGraphResult,
)
from app.graphs.models import GraphInputError
from app.stats.contingency import parse_contingency_input
from app.stats.contingency_models import ContingencyInput, ContingencyInputError

__all__ = ["compute_contingency_graph"]


def compute_contingency_graph(
    data: ContingencyInput, params: ContingencyGraphParams
) -> ContingencyGraphResult:
    """Build a grouped count bar figure from a contingency table snapshot."""
    try:
        row_labels, column_labels, counts = parse_contingency_input(data)
    except ContingencyInputError as exc:
        raise GraphInputError(str(exc)) from exc
    notes: list[str] = []
    if not row_labels:
        notes.append("The table has no rows to plot.")

    style = params.style
    colors = style.series_colors or [style.color]
    figure = go.Figure()
    if row_labels:
        positions = [float(index) for index in range(len(row_labels))]
        escaped_rows = [escape_text(label) for label in row_labels]
        for column_index, column_label in enumerate(column_labels):
            escaped_column = escape_text(column_label)
            column_counts = [row[column_index] for row in counts]
            trace_args: dict[str, Any] = {
                "x": positions,
                "y": column_counts,
                "name": escaped_column,
                "marker": {"color": colors[column_index % len(colors)]},
                "customdata": escaped_rows,
                "hovertemplate": f"%{{customdata}}<br>{escaped_column}: %{{y}}<extra></extra>",
            }
            if params.show_labels:
                trace_args["text"] = [str(count) for count in column_counts]
                trace_args["textposition"] = "outside"
                trace_args["cliponaxis"] = False
            figure.add_trace(go.Bar(**trace_args))
    layout = category_layout(style, row_labels)
    layout["showlegend"] = True
    layout["legend"] = {
        "orientation": "h",
        "yanchor": "bottom",
        "y": 1.02,
        "xanchor": "right",
        "x": 1,
    }
    payload = serialize_figure(figure, layout)
    return ContingencyGraphResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        figure=payload,
        row_labels=row_labels,
        column_labels=column_labels,
        counts=counts,
        notes=notes,
    )
