"""Shared layout and payload helpers for Column table graph builders."""

from __future__ import annotations

import html
import json
from dataclasses import dataclass
from typing import Any

import plotly.graph_objects as go
import plotly.io as pio

from app.graphs.models import (
    ColumnGraphParams,
    FigurePayload,
    GraphColumnResult,
)
from app.graphs.scene import ColumnScene

__all__ = [
    "BuiltFigure",
    "base_layout",
    "column_result",
    "escape_text",
    "figure_payload",
    "format_number",
    "line_shape",
    "parsed_notes",
    "rgba",
]


@dataclass(frozen=True)
class BuiltFigure:
    figure: FigurePayload
    columns: list[GraphColumnResult]
    notes: list[str]


def escape_text(text: str) -> str:
    return html.escape(text)


def rgba(hex_color: str, alpha: float) -> str:
    red = int(hex_color[1:3], 16)
    green = int(hex_color[3:5], 16)
    blue = int(hex_color[5:7], 16)
    return f"rgba({red},{green},{blue},{alpha})"


def format_number(value: float) -> str:
    return f"{value:.6g}"


def base_layout(
    params: ColumnGraphParams,
    titles: list[str],
    shapes: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    style = params.style
    count = len(titles)
    layout: dict[str, Any] = {
        "autosize": True,
        "showlegend": False,
        "hovermode": "closest",
        "paper_bgcolor": style.background_color,
        "plot_bgcolor": style.background_color,
        "font": {"family": style.font_family, "size": style.font_size},
        "margin": {"l": 70, "r": 30, "t": 55 if style.title else 30, "b": 75},
        "xaxis": {
            "automargin": True,
            "tickmode": "array",
            "tickvals": [float(index) for index in range(count)],
            "ticktext": [escape_text(title) for title in titles],
            "range": [-0.6, max(0.6, count - 0.4)],
            "title": {"text": escape_text(style.x_axis_title)},
        },
        "yaxis": {
            "automargin": True,
            "title": {"text": escape_text(style.y_axis_title)},
        },
    }
    if style.title:
        layout["title"] = {"text": escape_text(style.title), "x": 0.5}
    if shapes:
        layout["shapes"] = shapes
    return layout


def figure_payload(
    figure: go.Figure,
    params: ColumnGraphParams,
    titles: list[str],
    shapes: list[dict[str, Any]] | None = None,
) -> FigurePayload:
    figure.update_layout(**base_layout(params, titles, shapes))
    raw: dict[str, Any] = json.loads(pio.to_json(figure, validate=True))
    json.dumps(raw, allow_nan=False)
    data: list[dict[str, Any]] = raw["data"]
    layout: dict[str, Any] = raw["layout"]
    return FigurePayload(data=data, layout=layout)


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
