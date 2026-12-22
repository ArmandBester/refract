"""Shared Plotly builder for post-hoc point-and-interval plots."""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go

from app.graphs.common import escape_text, line_shape, serialize_figure, style_layout
from app.graphs.models import FigurePayload, GraphStyle

__all__ = ["build_interval_figure"]


def build_interval_figure(
    *,
    labels: list[str],
    estimates: list[float],
    ci_lowers: list[float],
    ci_uppers: list[float],
    style: GraphStyle,
    axis_title: str,
    estimate_label: str,
    interval_label: str,
    empty_note: str,
) -> tuple[FigurePayload, list[str]]:
    """Build a horizontal estimate-and-interval plot with a zero reference line."""
    figure = go.Figure()
    notes: list[str] = []
    if not estimates:
        notes.append(empty_note)
        return serialize_figure(figure, style_layout(style)), notes

    positions = [float(index) for index in range(len(estimates))]
    upper_errors = [upper - estimate for upper, estimate in zip(ci_uppers, estimates, strict=True)]
    lower_errors = [estimate - lower for estimate, lower in zip(estimates, ci_lowers, strict=True)]
    figure.add_trace(
        go.Scatter(
            x=estimates,
            y=positions,
            mode="markers",
            marker={"color": style.color, "size": style.point_size},
            error_x={
                "type": "data",
                "symmetric": False,
                "array": upper_errors,
                "arrayminus": lower_errors,
                "color": style.color,
                "thickness": 1.5,
                "width": 4,
            },
            customdata=[
                [escape_text(label), lower, upper, interval_label]
                for label, lower, upper in zip(labels, ci_lowers, ci_uppers, strict=True)
            ],
            hovertemplate=(
                f"%{{customdata[0]}}<br>{estimate_label}: %{{x:.4g}}"
                "<br>%{customdata[3]}: [%{customdata[1]:.4g}, %{customdata[2]:.4g}]"
                "<extra></extra>"
            ),
        )
    )
    shapes: list[dict[str, Any]] = [
        line_shape(0.0, 0.0, -0.5, len(estimates) - 0.5, style.color, width=1.0)
    ]
    layout = style_layout(style, shapes=shapes)
    layout["xaxis"] = {
        "automargin": True,
        "title": {"text": axis_title},
        "zeroline": False,
    }
    layout["yaxis"] = {
        "automargin": True,
        "title": {"text": "Comparison"},
        "tickmode": "array",
        "tickvals": positions,
        "ticktext": [escape_text(label) for label in labels],
        "range": [-0.6, max(0.6, len(estimates) - 0.4)],
    }
    return serialize_figure(figure, layout), notes
