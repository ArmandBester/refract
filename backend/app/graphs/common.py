"""Shared layout, serialization, and bar helpers for graph builders."""

from __future__ import annotations

import html
import json
import math
from dataclasses import dataclass
from typing import Any

import plotly.graph_objects as go
import plotly.io as pio

from app.graphs.models import ErrorBarType, FigurePayload, GraphColumnResult, GraphStyle
from app.graphs.scene import ColumnScene
from app.stats.descriptive_models import ColumnStats

__all__ = [
    "BuiltFigure",
    "bar_error",
    "category_layout",
    "column_result",
    "continuous_layout",
    "escape_text",
    "format_number",
    "line_shape",
    "parsed_notes",
    "rgba",
    "serialize_figure",
    "style_layout",
]

_BASE_BOTTOM_MARGIN = 75
_BOTTOM_MARGIN_FACTOR = 4.0
_BOTTOM_MARGIN_PADDING = 15
_TITLE_TOP_PADDING_FACTOR = 2.1
_TITLE_MIN_TOP_PADDING_PX = 30
_LEGEND_LINE_HEIGHT_FACTOR = 1.45
_LEGEND_TOP_GAP_PX = 10


@dataclass(frozen=True)
class BuiltFigure:
    figure: FigurePayload
    columns: list[GraphColumnResult]
    notes: list[str]


def _title_top_padding(font_size: float) -> int:
    return max(_TITLE_MIN_TOP_PADDING_PX, round(font_size * _TITLE_TOP_PADDING_FACTOR))


def escape_text(text: str) -> str:
    return html.escape(text)


def rgba(hex_color: str, alpha: float) -> str:
    red = int(hex_color[1:3], 16)
    green = int(hex_color[3:5], 16)
    blue = int(hex_color[5:7], 16)
    return f"rgba({red},{green},{blue},{alpha})"


def format_number(value: float) -> str:
    return f"{value:.6g}"


def style_layout(
    style: GraphStyle,
    *,
    showlegend: bool = False,
    shapes: list[dict[str, Any]] | None = None,
    margin: dict[str, int] | None = None,
) -> dict[str, Any]:
    title_padding = _title_top_padding(style.font_size)
    top_margin = max(55, title_padding + round(style.font_size) + 10) if style.title else 30
    bottom_margin = max(
        _BASE_BOTTOM_MARGIN,
        round(style.font_size * _BOTTOM_MARGIN_FACTOR + _BOTTOM_MARGIN_PADDING),
    )
    layout: dict[str, Any] = {
        "template": {},
        "autosize": True,
        "showlegend": showlegend,
        "hovermode": "closest",
        "paper_bgcolor": style.background_color,
        "plot_bgcolor": style.background_color,
        "font": {"family": style.font_family, "size": style.font_size},
        "margin": margin or {"l": 70, "r": 30, "t": top_margin, "b": bottom_margin},
    }
    if style.title:
        layout["title"] = {
            "text": escape_text(style.title),
            "x": 0.5,
            "yref": "container",
            "y": 1.0,
            "yanchor": "top",
            "pad": {"t": title_padding},
        }
    if shapes:
        layout["shapes"] = shapes
    return layout


def category_layout(
    style: GraphStyle,
    titles: list[str],
    shapes: list[dict[str, Any]] | None = None,
    annotations: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Layout for categorical x positions, one tick label per table column or group."""
    count = len(titles)
    layout = style_layout(style, showlegend=False, shapes=shapes)
    if annotations:
        layout["annotations"] = annotations
    layout["xaxis"] = {
        "automargin": True,
        "tickmode": "array",
        "tickvals": [float(index) for index in range(count)],
        "ticktext": [escape_text(title) for title in titles],
        "range": [-0.6, max(0.6, count - 0.4)],
        "title": {"text": escape_text(style.x_axis_title)},
    }
    layout["yaxis"] = {
        "automargin": True,
        "title": {"text": escape_text(style.y_axis_title)},
    }
    return layout


def continuous_layout(
    style: GraphStyle,
    *,
    showlegend: bool = False,
    shapes: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Layout for continuous numeric x/y axes."""
    layout = style_layout(style, showlegend=showlegend, shapes=shapes)
    layout["xaxis"] = {
        "automargin": True,
        "title": {"text": escape_text(style.x_axis_title)},
    }
    layout["yaxis"] = {
        "automargin": True,
        "title": {"text": escape_text(style.y_axis_title)},
    }
    if showlegend:
        legend_line_height = style.font_size * _LEGEND_LINE_HEIGHT_FACTOR
        layout["margin"]["t"] = round(
            layout["margin"]["t"] + legend_line_height + _LEGEND_TOP_GAP_PX
        )
        layout["legend"] = {
            "orientation": "h",
            "yanchor": "bottom",
            "y": 1.02,
            "xanchor": "right",
            "x": 1,
        }
    return layout


def serialize_figure(figure: go.Figure, layout: dict[str, Any]) -> FigurePayload:
    """Validate and parse a Plotly figure into strict JSON data/layout payloads."""
    figure.update_layout(**layout)
    raw: dict[str, Any] = json.loads(pio.to_json(figure, validate=True))
    data: list[dict[str, Any]] = raw["data"]
    parsed_layout: dict[str, Any] = raw["layout"]
    # Plotly merges its large default template even when an empty template is set;
    # the figure already carries explicit style fields, so keep the wire template empty.
    parsed_layout["template"] = {}
    json.dumps(raw, allow_nan=False)
    return FigurePayload(data=data, layout=parsed_layout)


def parsed_notes(scene: ColumnScene) -> list[str]:
    notes: list[str] = []
    if scene.parsed.non_numeric:
        notes.append(f"{scene.parsed.non_numeric} non-numeric or non-finite cell(s) were ignored.")
    return notes


def column_result(
    scene: ColumnScene,
    *,
    available: bool,
    note: str | None = None,
    notes: list[str] | None = None,
) -> GraphColumnResult:
    return GraphColumnResult(
        column_index=scene.column_index,
        title=scene.title,
        n=len(scene.parsed.values),
        missing=scene.parsed.missing,
        non_numeric=scene.parsed.non_numeric,
        available=available,
        note=note,
        notes=notes if notes is not None else [],
    )


def bar_error(
    stats: ColumnStats,
    error_bar: ErrorBarType,
    *,
    subject: str = "column",
) -> tuple[float | None, list[str]]:
    """Return a bar's error-bar half-length and any availability note."""
    notes: list[str] = []
    error: float | None
    if error_bar == "sd":
        error = stats.sd
    elif error_bar == "sem":
        error = stats.sem
    elif error_bar == "ci":
        if stats.ci_lower is None or stats.ci_upper is None:
            error = None
        else:
            error = (stats.ci_upper - stats.ci_lower) / 2.0
    else:
        return None, notes
    if error is None or not math.isfinite(error) or error < 0:
        notes.append(f"Error bar could not be computed for this {subject}.")
        return None, notes
    return error, notes


def line_shape(
    x0: float,
    x1: float,
    y0: float,
    y1: float,
    color: str,
    width: float = 1.5,
) -> dict[str, Any]:
    return {
        "type": "line",
        "xref": "x",
        "yref": "y",
        "x0": x0,
        "x1": x1,
        "y0": y0,
        "y1": y1,
        "line": {"color": color, "width": width},
    }
