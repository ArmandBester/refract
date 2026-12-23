"""Shared helpers for XY figure builders."""

from __future__ import annotations

from dataclasses import dataclass

import plotly.graph_objects as go

from app.graphs.common import continuous_layout, serialize_figure
from app.graphs.models import FigurePayload, GraphSeriesResult, XyGraphParams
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
    "row_notes",
    "series_result",
    "unavailable_figure",
]
