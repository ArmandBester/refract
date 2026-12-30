"""Size legend layout for bubble plots."""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go

from app.graphs.bubble_helpers import (
    _CATEGORY_LEGEND_CLEARANCE,
    _marker_size,
    _size_legend_values,
    _title,
)
from app.graphs.bubble_models import BubbleGraphInput, BubbleGraphParams, BubbleGraphStyle
from app.graphs.common import escape_text, format_number


def add_size_legend(
    figure: go.Figure,
    layout: dict[str, Any],
    params: BubbleGraphParams,
    style: BubbleGraphStyle,
    sizes: list[float],
    size_range_min: float,
    size_range_max: float,
    base_marker: dict[str, Any],
    categorical_colors: dict[str, str] | None,
    notes: list[str],
    data: BubbleGraphInput,
) -> None:
    """Add the inset size legend and update the layout."""
    reference_values = _size_legend_values(sizes)
    reference_sizes = [
        _marker_size(
            value,
            size_range_min,
            size_range_max,
            params.bubble_min_size,
            params.bubble_max_size,
        )
        for value in reference_values
    ]
    assert params.size_column is not None
    legend_size_title = _title(data.columns[params.size_column], params.size_column)
    gap = max(14.0, style.font_size)
    cursor = 0.0
    centers: list[float] = []
    for reference_size in reference_sizes:
        centers.append(cursor + reference_size / 2.0)
        cursor += reference_size + gap
    figure.add_trace(
        go.Scatter(
            x=centers,
            y=[0.0] * len(centers),
            xaxis="x2",
            yaxis="y2",
            mode="markers+text",
            text=[format_number(value) for value in reference_values],
            textposition="bottom center",
            textfont={"size": style.font_size},
            marker={
                "size": reference_sizes,
                **base_marker,
                "color": style.color,
            },
            showlegend=False,
            hoverinfo="skip",
            cliponaxis=False,
        )
    )
    has_colorbar = categorical_colors is None and params.color_column is not None
    corner: str = params.size_legend_position
    if corner == "auto":
        corner = "top_left" if has_colorbar else "top_right"
    elif has_colorbar and corner.endswith("_right"):
        corner = corner.removesuffix("_right") + "_left"
        notes.append(
            "Size legend moved to the left margin because the colorbar uses the right margin."
        )
    if corner.endswith("_left"):
        layout.setdefault("xaxis", {})["domain"] = [0.18, 1.0]
        layout["xaxis2"] = {
            "domain": [0.0, 0.16],
            "range": [0.0, max(cursor - gap, 1.0)],
            "visible": False,
            "fixedrange": True,
            "anchor": "y2",
        }
    else:
        layout.setdefault("xaxis", {})["domain"] = [0.0, 0.82]
        layout["xaxis2"] = {
            "domain": [0.84, 1.0],
            "range": [0.0, max(cursor - gap, 1.0)],
            "visible": False,
            "fixedrange": True,
            "anchor": "x2",
        }
    y_bottom = 0.05
    if corner.startswith("top_"):
        y_bottom = 0.62
        if categorical_colors is not None:
            y_bottom -= _CATEGORY_LEGEND_CLEARANCE
    layout["yaxis2"] = {
        "domain": [y_bottom, y_bottom + 0.33],
        "range": [-1.0, 1.0],
        "visible": False,
        "fixedrange": True,
        "anchor": "x2",
    }
    layout.setdefault("annotations", []).append(
        {
            "text": escape_text(legend_size_title),
            "xref": "x2 domain",
            "yref": "y2 domain",
            "x": 0.5,
            "y": 1.15,
            "yanchor": "bottom",
            "showarrow": False,
            "font": {"size": style.font_size},
        }
    )
