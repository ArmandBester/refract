"""Plotly figure builder for the contingency count graph."""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go

from app.graphs.common import category_layout, escape_text, serialize_figure
from app.graphs.contingency_models import (
    ContingencyGraphParams,
    ContingencyGraphResult,
)
from app.graphs.models import FigurePayload, GraphInputError
from app.stats.contingency import parse_contingency_input
from app.stats.contingency_models import ContingencyInput, ContingencyInputError

__all__ = ["compute_contingency_graph"]


def _series_color(params: ContingencyGraphParams, index: int) -> str:
    colors = params.style.series_colors or [params.style.color]
    return colors[index % len(colors)]


def _build_figure(
    row_labels: list[str],
    column_labels: list[str],
    counts: list[list[int]],
    params: ContingencyGraphParams,
) -> FigurePayload:
    style = params.style
    figure = go.Figure()
    positions = [float(index) for index in range(len(row_labels))]
    escaped_rows = [escape_text(label) for label in row_labels]
    if row_labels:
        for column_index, column_label in enumerate(column_labels):
            escaped_column = escape_text(column_label)
            column_counts = [row[column_index] for row in counts]
            trace_args: dict[str, Any] = {
                "x": positions,
                "y": column_counts,
                "name": escaped_column,
                "marker": {"color": _series_color(params, column_index)},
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
    return serialize_figure(figure, layout)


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
    figure = _build_figure(row_labels, column_labels, counts, params)
    return ContingencyGraphResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        figure=figure,
        row_labels=row_labels,
        column_labels=column_labels,
        counts=counts,
        notes=notes,
    )
