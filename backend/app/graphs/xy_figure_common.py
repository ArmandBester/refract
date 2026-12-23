"""Shared helpers for XY figure builders."""

from __future__ import annotations

from dataclasses import dataclass

import plotly.graph_objects as go

from app.graphs.common import continuous_layout, escape_text, serialize_figure
from app.graphs.models import (
    FigurePayload,
    GraphSeriesResult,
    XyGraphParams,
    XyGraphStyle,
)
from app.graphs.scene import XySeriesScene


@dataclass(frozen=True)
class BuiltXyFigure:
    figure: FigurePayload
    series: list[GraphSeriesResult]
    notes: list[str]


def row_notes(scene: XySeriesScene) -> list[str]:
    notes: list[str] = []
    if scene.missing:
        notes.append(f"{scene.missing} row(s) with missing X or Y were ignored.")
    if scene.non_numeric:
        notes.append(
            f"{scene.non_numeric} row(s) with non-numeric or non-finite X or Y were ignored."
        )
    return notes


def series_result(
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


def curve_trace(
    xs: list[float], ys: list[float], *, name: str, style: XyGraphStyle
) -> go.Scatter:
    return go.Scatter(
        x=xs,
        y=ys,
        mode="lines",
        name=name,
        line={"color": style.color, "width": style.line_width},
        hovertemplate="Fitted curve<br>X: %{x}<br>Y: %{y}<extra></extra>",
    )


def point_trace(scene: XySeriesScene, *, style: XyGraphStyle) -> go.Scatter:
    points = scene.points
    return go.Scatter(
        x=[point[0] for point in points],
        y=[point[1] for point in points],
        mode="markers",
        name=scene.title,
        marker={
            "color": style.color,
            "size": style.point_size,
            "symbol": style.point_shape,
        },
        hovertemplate=(
            f"{escape_text(scene.title)}<br>X: %{{x}}<br>Y: %{{y}}<extra></extra>"
        ),
    )


def unavailable_figure(
    scenes: list[XySeriesScene], params: XyGraphParams, note: str
) -> BuiltXyFigure:
    return BuiltXyFigure(
        figure=serialize_figure(go.Figure(), continuous_layout(params.style)),
        series=[
            series_result(scene, available=False, note=note, notes=row_notes(scene))
            for scene in scenes
        ],
        notes=["No series could be plotted for this graph."],
    )


__all__ = [
    "BuiltXyFigure",
    "curve_trace",
    "point_trace",
    "row_notes",
    "series_result",
    "unavailable_figure",
]
