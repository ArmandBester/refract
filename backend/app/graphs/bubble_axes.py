"""Axis and reference-line layout helpers for bubble plots."""

from __future__ import annotations

from typing import Any

from app.graphs.bubble_models import BubbleGraphParams, BubbleGraphStyle
from app.graphs.common import format_number


def _apply_axis_controls(
    layout: dict[str, Any], params: BubbleGraphParams, style: BubbleGraphStyle
) -> None:
    for axis, scale, low, high in (
        ("xaxis", params.x_axis_scale, params.x_axis_min, params.x_axis_max),
        ("yaxis", params.y_axis_scale, params.y_axis_min, params.y_axis_max),
    ):
        layout[axis]["type"] = scale
        if low is not None and high is not None:
            layout[axis]["range"] = [low, high]
    shapes: list[dict[str, Any]] = []
    annotations: list[dict[str, Any]] = []
    line_style = {"color": "#777777", "width": 1.0, "dash": "dash"}
    label_font = {"size": max(style.font_size - 2.0, 6.0), "color": "#555555"}
    for value in params.x_reference_lines:
        shapes.append(
            {
                "type": "line",
                "xref": "x",
                "yref": "paper",
                "x0": value,
                "x1": value,
                "y0": 0.0,
                "y1": 1.0,
                "line": line_style,
            }
        )
        annotations.append(
            {
                "text": format_number(value),
                "xref": "x",
                "yref": "paper",
                "x": value,
                "y": 0.98,
                "xanchor": "center",
                "yanchor": "top",
                "showarrow": False,
                "font": label_font,
            }
        )
    for value in params.y_reference_lines:
        shapes.append(
            {
                "type": "line",
                "xref": "paper",
                "yref": "y",
                "x0": 0.0,
                "x1": 1.0,
                "y0": value,
                "y1": value,
                "line": line_style,
            }
        )
        annotations.append(
            {
                "text": format_number(value),
                "xref": "paper",
                "yref": "y",
                "x": 0.98,
                "y": value,
                "xanchor": "right",
                "yanchor": "middle",
                "showarrow": False,
                "font": label_font,
            }
        )
    if shapes:
        layout.setdefault("shapes", []).extend(shapes)
        layout.setdefault("annotations", []).extend(annotations)
