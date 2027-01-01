"""Shared helpers for XY figure builders."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

import plotly.graph_objects as go

from app.graphs.common import continuous_layout, escape_text, rgba, serialize_figure
from app.graphs.models import (
    FigurePayload,
    GraphSeriesResult,
    XyGraphParams,
    XyGraphStyle,
    XyRefitComparison,
    XySeriesStyle,
)
from app.graphs.scene import XySeriesScene


class InterpolationLike(Protocol):
    @property
    def target_y(self) -> float: ...

    @property
    def x(self) -> float: ...

    @property
    def ci_lower(self) -> float | None: ...

    @property
    def ci_upper(self) -> float | None: ...


@dataclass(frozen=True)
class BuiltXyFigure:
    figure: FigurePayload
    series: list[GraphSeriesResult]
    notes: list[str]
    refit_flagged_indices: list[int] = field(default_factory=list)
    refit_comparisons: list[XyRefitComparison] = field(default_factory=list)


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


def resolve_series_style(style: XyGraphStyle, index: int) -> XySeriesStyle | XyGraphStyle:
    """Return the explicit style for a zero-based series index."""
    if style.series_styles:
        return style.series_styles[index % len(style.series_styles)]
    return style


def band_label(confidence_level: float) -> str:
    return f"{confidence_level * 100:g}%"


def add_band(
    figure: go.Figure,
    xs: list[float],
    lower: list[float],
    upper: list[float],
    *,
    name: str,
    color: str,
    alpha: float,
    row: int = 1,
    col: int = 1,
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
        row=row,
        col=col,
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
        row=row,
        col=col,
    )


def residual_trace(
    xs: list[float],
    ys: Sequence[float | None],
    *,
    name: str,
    style: XyGraphStyle,
    showlegend: bool = False,
    series_index: int = 0,
) -> go.Scatter:
    resolved = resolve_series_style(style, series_index)
    return go.Scatter(
        x=xs,
        y=ys,
        mode="markers",
        name=name,
        showlegend=showlegend,
        marker={
            "color": resolved.color,
            "size": style.point_size,
            "symbol": resolved.point_shape,
        },
        hovertemplate=(
            "Standardized residual<br>X: %{x}<br>Standardized residual: %{y}<extra></extra>"
        ),
    )


def residual_threshold_shapes(
    x_min: float,
    x_max: float,
    xref: str,
    yref: str,
    *,
    threshold: float = 2.0,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    threshold_color = "#b23a48"

    def horizontal(value: float, color: str) -> dict[str, Any]:
        return {
            "type": "line",
            "xref": xref,
            "yref": yref,
            "x0": x_min,
            "x1": x_max,
            "y0": value,
            "y1": value,
            "line": {"color": color, "width": 1.0, "dash": "dash"},
        }

    shapes = [
        horizontal(0.0, "#6b7280"),
        horizontal(threshold, threshold_color),
        horizontal(-threshold, threshold_color),
    ]
    annotations = [
        {
            "xref": xref,
            "yref": yref,
            "x": x_max,
            "y": threshold,
            "xanchor": "right",
            "yanchor": "bottom",
            "text": f"±{threshold:g}",
            "showarrow": False,
            "font": {"size": 11, "color": threshold_color},
        }
    ]
    return shapes, annotations


def curve_trace(
    xs: list[float],
    ys: list[float],
    *,
    name: str,
    style: XyGraphStyle,
    series_index: int = 0,
) -> go.Scatter:
    resolved = resolve_series_style(style, series_index)
    return go.Scatter(
        x=xs,
        y=ys,
        mode="lines",
        name=name,
        line={"color": resolved.color, "width": style.line_width},
        hovertemplate="Fitted curve<br>X: %{x}<br>Y: %{y}<extra></extra>",
    )


def point_trace(scene: XySeriesScene, *, style: XyGraphStyle, series_index: int = 0) -> go.Scatter:
    points = scene.points
    resolved = resolve_series_style(style, series_index)
    return go.Scatter(
        x=[point[0] for point in points],
        y=[point[1] for point in points],
        mode="markers",
        name=scene.title,
        marker={
            "color": resolved.color,
            "size": style.point_size,
            "symbol": resolved.point_shape,
        },
        hovertemplate=(f"{escape_text(scene.title)}<br>X: %{{x}}<br>Y: %{{y}}<extra></extra>"),
    )


def interpolation_traces(
    interpolations: Sequence[InterpolationLike],
    *,
    style: XyGraphStyle,
    series_index: int = 0,
    name_prefix: str,
) -> list[go.Scatter]:
    """Return marker traces with horizontal confidence interval bars."""
    resolved = resolve_series_style(style, series_index)
    groups: dict[float, list[InterpolationLike]] = {}
    for point in interpolations:
        groups.setdefault(point.target_y, []).append(point)
    traces: list[go.Scatter] = []
    for target, points in groups.items():
        upper = [
            point.ci_upper - point.x if point.ci_upper is not None else 0.0 for point in points
        ]
        lower = [
            point.x - point.ci_lower if point.ci_lower is not None else 0.0 for point in points
        ]
        traces.append(
            go.Scatter(
                x=[point.x for point in points],
                y=[target for _ in points],
                mode="markers",
                name=f"{name_prefix}{target:g}",
                marker={
                    "color": resolved.color,
                    "size": style.point_size,
                    "symbol": "x",
                },
                error_x={
                    "type": "data",
                    "symmetric": False,
                    "array": upper,
                    "arrayminus": lower,
                    "visible": True,
                    "color": resolved.color,
                    "thickness": 1.2,
                    "width": 0,
                },
                hovertemplate=(
                    f"Interpolated X for Y = {target:g}<br>X: %{{x}}<br>Y: %{{y}}<extra></extra>"
                ),
            )
        )
    return traces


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
        refit_flagged_indices=[],
        refit_comparisons=[],
    )


__all__ = [
    "BuiltXyFigure",
    "add_band",
    "band_label",
    "curve_trace",
    "interpolation_traces",
    "point_trace",
    "residual_threshold_shapes",
    "residual_trace",
    "resolve_series_style",
    "row_notes",
    "series_result",
    "unavailable_figure",
]
