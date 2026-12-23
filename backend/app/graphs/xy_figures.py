"""Plotly figure builder for XY table scatter and line graphs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import plotly.graph_objects as go
from plotly.subplots import make_subplots

from app.graphs.common import (
    continuous_layout,
    escape_text,
    rgba,
    serialize_figure,
    style_layout,
)
from app.graphs.models import FigurePayload, GraphSeriesResult, XyGraphParams
from app.graphs.scene import XySeriesScene
from app.stats.simple_linear_regression_bands import (
    REGRESSION_BAND_GRID_POINTS,
    compute_regression_bands,
)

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


def _band_label(confidence_level: float) -> str:
    return f"{confidence_level * 100:g}%"


def _add_band(
    figure: go.Figure,
    xs: list[float],
    lower: list[float],
    upper: list[float],
    *,
    name: str,
    color: str,
    alpha: float,
) -> None:
    figure.add_trace(
        go.Scatter(
            x=xs,
            y=lower,
            mode="lines",
            line={"width": 0},
            showlegend=False,
            hoverinfo="skip",
        ),
        row=1,
        col=1,
    )
    figure.add_trace(
        go.Scatter(
            x=xs,
            y=upper,
            mode="lines",
            line={"width": 0},
            fill="tonexty",
            fillcolor=rgba(color, alpha),
            name=name,
            showlegend=True,
            hoverinfo="skip",
        ),
        row=1,
        col=1,
    )


def _build_regression_figure(scene: XySeriesScene, params: XyGraphParams) -> BuiltXyFigure:
    style = params.style
    notes = _row_notes(scene)
    points = scene.points
    if not points:
        return BuiltXyFigure(
            figure=serialize_figure(go.Figure(), continuous_layout(style)),
            series=[
                _series_result(
                    scene,
                    available=False,
                    note="No numeric X-Y pairs",
                    notes=notes,
                )
            ],
            notes=["No series could be plotted for this graph."],
        )
    bands = compute_regression_bands(
        points, params.confidence_level, REGRESSION_BAND_GRID_POINTS
    )
    if not bands.available or bands.slope is None or bands.intercept is None:
        return BuiltXyFigure(
            figure=serialize_figure(go.Figure(), continuous_layout(style)),
            series=[_series_result(scene, available=False, note=bands.note, notes=notes)],
            notes=["No series could be plotted for this graph."],
        )

    grid_x = [point.x for point in bands.points]
    figure = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.1,
        row_heights=[0.68, 0.32],
    )
    label = _band_label(params.confidence_level)
    _add_band(
        figure,
        grid_x,
        [point.prediction_lower for point in bands.points],
        [point.prediction_upper for point in bands.points],
        name=f"{label} prediction band",
        color=style.color,
        alpha=0.12,
    )
    _add_band(
        figure,
        grid_x,
        [point.confidence_lower for point in bands.points],
        [point.confidence_upper for point in bands.points],
        name=f"{label} confidence band",
        color=style.color,
        alpha=0.28,
    )
    figure.add_trace(
        go.Scatter(
            x=grid_x,
            y=[point.fitted for point in bands.points],
            mode="lines",
            name="Fitted line",
            line={"color": style.color, "width": style.line_width},
            hovertemplate="Fitted line<br>X: %{x}<br>Y: %{y}<extra></extra>",
        ),
        row=1,
        col=1,
    )
    observed_x = [point[0] for point in points]
    figure.add_trace(
        go.Scatter(
            x=observed_x,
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
        ),
        row=1,
        col=1,
    )
    residual_y = [
        y - (bands.intercept + bands.slope * x) for x, y in points
    ]
    figure.add_trace(
        go.Scatter(
            x=observed_x,
            y=residual_y,
            mode="markers",
            name="Residuals",
            marker={
                "color": style.color,
                "size": style.point_size,
                "symbol": style.point_shape,
            },
            hovertemplate="Residual<br>X: %{x}<br>Residual: %{y}<extra></extra>",
        ),
        row=2,
        col=1,
    )
    layout = style_layout(
        style,
        showlegend=True,
        shapes=[
            {
                "type": "line",
                "xref": "x2",
                "yref": "y2",
                "x0": min(observed_x),
                "x1": max(observed_x),
                "y0": 0.0,
                "y1": 0.0,
                "line": {"color": "#6b7280", "width": 1.0, "dash": "dash"},
            }
        ],
    )
    layout["margin"] = {"l": 70, "r": 30, "t": 80 if style.title else 60, "b": 75}
    layout["xaxis"] = {"automargin": True, "title": {"text": ""}}
    layout["xaxis2"] = {
        "automargin": True,
        "title": {"text": escape_text(style.x_axis_title)},
    }
    layout["yaxis"] = {
        "automargin": True,
        "title": {"text": escape_text(style.y_axis_title)},
    }
    layout["yaxis2"] = {"automargin": True, "title": {"text": "Residual"}}
    return BuiltXyFigure(
        figure=serialize_figure(figure, layout),
        series=[_series_result(scene, available=True, notes=notes)],
        notes=[],
    )


def build_xy_figure(scenes: list[XySeriesScene], params: XyGraphParams) -> BuiltXyFigure:
    """Build a scatter, line, or regression figure from row-ordered XY series scenes."""
    if params.graph_type == "regression":
        return _build_regression_figure(scenes[0], params)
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
