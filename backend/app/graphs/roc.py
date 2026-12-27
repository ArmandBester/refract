"""Plotly figure builder for ROC curves."""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go

from app.graphs.common import continuous_layout, escape_text, serialize_figure
from app.graphs.roc_models import RocGraphParams, RocGraphResult
from app.stats.roc_models import RocResult

__all__ = ["compute_roc_graph"]

_DIAGONAL_COLOR = "#9aa5b1"


def _annotation_text(analysis: RocResult) -> str:
    if not analysis.available or analysis.auc is None:
        return "AUC: not available"
    if analysis.ci_lower is not None and analysis.ci_upper is not None:
        return f"AUC = {analysis.auc:.4f} (CI {analysis.ci_lower:.4f} to {analysis.ci_upper:.4f})"
    return f"AUC = {analysis.auc:.4f}"


def _curve_coordinates(analysis: RocResult) -> tuple[list[float], list[float]]:
    xs = [1.0 - point.specificity for point in analysis.points]
    ys = [point.sensitivity for point in analysis.points]
    return xs, ys


def compute_roc_graph(analysis: RocResult, params: RocGraphParams) -> RocGraphResult:
    """Build the ROC curve, diagonal reference line, and optional AUC annotation."""
    style = params.style
    notes = list(analysis.notes)
    figure = go.Figure()
    if analysis.available:
        xs, ys = _curve_coordinates(analysis)
        figure.add_trace(
            go.Scatter(
                x=xs,
                y=ys,
                mode="lines",
                name="ROC curve",
                showlegend=False,
                line={"color": style.color, "width": style.line_width},
                hovertemplate=("1 - specificity %{x:.4f}<br>Sensitivity %{y:.4f}<extra></extra>"),
            )
        )
    else:
        notes.append("The ROC analysis is not available, so the graph has no curve.")

    if params.show_diagonal:
        figure.add_trace(
            go.Scatter(
                x=[0.0, 1.0],
                y=[0.0, 1.0],
                mode="lines",
                name="Chance",
                showlegend=False,
                hoverinfo="skip",
                line={"color": _DIAGONAL_COLOR, "width": 1.0, "dash": "dash"},
            )
        )

    layout = continuous_layout(style)
    layout["xaxis"]["range"] = [0.0, 1.02]
    layout["xaxis"]["dtick"] = 0.2
    layout["yaxis"]["range"] = [0.0, 1.02]
    layout["yaxis"]["dtick"] = 0.2
    if params.show_auc_annotation:
        annotations: list[dict[str, Any]] = [
            {
                "text": escape_text(_annotation_text(analysis)),
                "xref": "paper",
                "yref": "paper",
                "x": 0.98,
                "y": 0.98,
                "xanchor": "right",
                "yanchor": "top",
                "showarrow": False,
                "font": {"size": style.font_size},
            }
        ]
        layout["annotations"] = annotations
    payload = serialize_figure(figure, layout)
    return RocGraphResult(
        table_id=analysis.table_id,
        table_name=analysis.table_name,
        kind=analysis.kind,
        params=params,
        figure=payload,
        groups=analysis.groups,
        auc=analysis.auc,
        ci_lower=analysis.ci_lower,
        ci_upper=analysis.ci_upper,
        notes=notes,
    )
