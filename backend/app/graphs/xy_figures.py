"""Plotly figure builder for XY table scatter and line graphs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import plotly.graph_objects as go

from app.graphs.common import (
    continuous_layout,
    escape_text,
    serialize_figure,
)
from app.graphs.models import FigurePayload, GraphSeriesResult, XyGraphParams
from app.graphs.scene import XySeriesScene

__all__ = ["BuiltXyFigure", "build_xy_figure"]


@dataclass(frozen=True)
class BuiltXyFigure:
    figure: FigurePayload
    series: list[GraphSeriesResult]
    notes: list[str]


def _row_notes(scene: XySeriesScene) -> list[str]:
    notes: list[str] = []
    if scene.missing:
        notes.append(f"{scene.missing} row(s) with missing X or Y were ignored.")
    if scene.non_numeric:
        notes.append(
            f"{scene.non_numeric} row(s) with non-numeric or non-finite X or Y were ignored."
        )
    return notes


def _series_result(
    scene: XySeriesScene,
    *,
    available: bool,
    note: str | None = None,
    notes: list[str],
) -> GraphSeriesResult:
    return GraphSeriesResult(
        column_index=scene.column_index,
        title=scene.title,
        n=len(scene.points),
        missing=scene.missing,
        non_numeric=scene.non_numeric,
        available=available,
        note=note,
        notes=notes,
    )


def _line_coordinates(
    rows: list[tuple[float, float] | None],
) -> tuple[list[float | None], list[float | None]]:
    """Return row-ordered coordinates with internal gaps represented by ``None``."""
    start = 0
    end = len(rows)
    while start < end and rows[start] is None:
        start += 1
    while end > start and rows[end - 1] is None:
        end -= 1
    xs: list[float | None] = []
    ys: list[float | None] = []
    for point in rows[start:end]:
        if point is None:
            xs.append(None)
            ys.append(None)
        else:
            xs.append(point[0])
            ys.append(point[1])
    return xs, ys


def build_xy_figure(scenes: list[XySeriesScene], params: XyGraphParams) -> BuiltXyFigure:
    """Build a scatter or line figure from row-ordered XY series scenes."""
    style = params.style
    show_legend = len(scenes) > 1
    figure = go.Figure()
    results: list[GraphSeriesResult] = []

    for scene in scenes:
        notes = _row_notes(scene)
        points = scene.points
        if not points:
            results.append(
                _series_result(
                    scene,
                    available=False,
                    note="No numeric X-Y pairs",
                    notes=notes,
                )
            )
            continue

        if params.graph_type == "line":
            xs, ys = _line_coordinates(scene.rows)
            mode = "lines+markers"
        else:
            xs = [point[0] for point in points]
            ys = [point[1] for point in points]
            mode = "markers"

        trace_args: dict[str, Any] = {
            "x": xs,
            "y": ys,
            "mode": mode,
            "name": scene.title,
            "marker": {
                "color": style.color,
                "size": style.point_size,
                "symbol": style.point_shape,
            },
            "showlegend": show_legend,
            "hovertemplate": (
                f"{escape_text(scene.title)}<br>X: %{{x}}<br>Y: %{{y}}<extra></extra>"
            ),
        }
        if params.graph_type == "line":
            trace_args["line"] = {"color": style.color, "width": style.line_width}
        figure.add_trace(go.Scatter(**trace_args))
        results.append(_series_result(scene, available=True, notes=notes))

    payload = serialize_figure(figure, continuous_layout(style, showlegend=show_legend))
    source_notes = (
        []
        if any(series.available for series in results)
        else ["No series could be plotted for this graph."]
    )
    return BuiltXyFigure(figure=payload, series=results, notes=source_notes)
