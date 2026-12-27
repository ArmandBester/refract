"""Plotly figure builder for Bland-Altman plots."""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go

from app.graphs.bland_altman_models import BlandAltmanGraphParams, BlandAltmanGraphResult
from app.graphs.common import continuous_layout, escape_text, serialize_figure
from app.stats.bland_altman_models import BlandAltmanResult

__all__ = ["compute_bland_altman_graph"]

_ZERO_COLOR = "#9aa5b1"


def _annotation_text(
    analysis: BlandAltmanResult, *, include_summary: bool, include_proportional: bool
) -> str | None:
    lines: list[str] = []
    if include_summary:
        if not analysis.available or analysis.bias is None:
            lines.append("Bland-Altman: not available")
        else:
            lines.append(f"Bias = {analysis.bias:.4g}")
            if analysis.lower_loa is not None and analysis.upper_loa is not None:
                lines.append(f"LoA = {analysis.lower_loa:.4g} to {analysis.upper_loa:.4g}")
    if include_proportional:
        if analysis.proportional_available and analysis.proportional_slope is not None:
            if analysis.proportional_p_value is not None:
                lines.append(
                    f"Proportional bias: slope = {analysis.proportional_slope:.4g}, "
                    f"p = {analysis.proportional_p_value:.4g}"
                )
            else:
                lines.append(
                    f"Proportional bias: slope = {analysis.proportional_slope:.4g}, p not available"
                )
        else:
            lines.append("Proportional bias: not available")
    if not lines:
        return None
    return "<br>".join(escape_text(line) for line in lines)


def _horizontal_line(y: float, *, color: str, width: float, dash: str) -> dict[str, Any]:
    return {
        "type": "line",
        "xref": "paper",
        "yref": "y",
        "x0": 0.0,
        "x1": 1.0,
        "y0": y,
        "y1": y,
        "line": {"color": color, "width": width, "dash": dash},
    }


def compute_bland_altman_graph(
    analysis: BlandAltmanResult, params: BlandAltmanGraphParams
) -> BlandAltmanGraphResult:
    """Build the Bland-Altman scatter plot with bias, zero, and LoA lines."""
    style = params.style
    notes = list(analysis.notes)
    figure = go.Figure()
    shapes: list[dict[str, Any]] = []
    if analysis.available:
        figure.add_trace(
            go.Scatter(
                x=[point.mean for point in analysis.points],
                y=[point.difference for point in analysis.points],
                mode="markers",
                name="Pairs",
                showlegend=False,
                marker={
                    "color": style.color,
                    "symbol": style.point_shape,
                    "size": style.point_size,
                },
                hovertemplate="Mean %{x:.4g}<br>Difference %{y:.4g}<extra></extra>",
            )
        )
        if params.show_zero_line:
            shapes.append(_horizontal_line(0.0, color=_ZERO_COLOR, width=1.0, dash="dot"))
        if params.show_bias_line and analysis.bias is not None:
            shapes.append(
                _horizontal_line(
                    analysis.bias, color=style.color, width=style.line_width, dash="solid"
                )
            )
        if (
            params.show_loa_lines
            and analysis.lower_loa is not None
            and analysis.upper_loa is not None
        ):
            for value in (analysis.lower_loa, analysis.upper_loa):
                shapes.append(
                    _horizontal_line(value, color=style.color, width=style.line_width, dash="dash")
                )
    else:
        notes.append("The Bland-Altman analysis is not available, so the graph has no points.")
    layout = continuous_layout(style, shapes=shapes or None)
    annotation_text = _annotation_text(
        analysis,
        include_summary=params.show_annotations,
        include_proportional=params.show_proportional_bias_annotation,
    )
    if annotation_text is not None:
        layout["annotations"] = [
            {
                "text": annotation_text,
                "xref": "paper",
                "yref": "paper",
                "x": 0.02,
                "y": 0.98,
                "xanchor": "left",
                "yanchor": "top",
                "showarrow": False,
                "font": {"size": style.font_size},
            }
        ]
    payload = serialize_figure(figure, layout)
    return BlandAltmanGraphResult(
        table_id=analysis.table_id,
        table_name=analysis.table_name,
        kind=analysis.kind,
        params=params,
        figure=payload,
        bias=analysis.bias,
        lower_loa=analysis.lower_loa,
        upper_loa=analysis.upper_loa,
        notes=notes,
    )
