"""Plotly figure builder for XY table scatter and line graphs."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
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
from app.stats.nonlinear_regression_fit import fit_nonlinear
from app.stats.simple_linear_regression_bands import (
    REGRESSION_BAND_GRID_POINTS,
    compute_regression_bands,
)
from app.stats.simple_linear_regression_fit import fit_linear
from app.stats.simple_linear_regression_influence import (
    compute_influence_diagnostics,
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

    def unavailable(note: str) -> BuiltXyFigure:
        return BuiltXyFigure(
            figure=serialize_figure(go.Figure(), continuous_layout(style)),
            series=[_series_result(scene, available=False, note=note, notes=notes)],
            notes=["No series could be plotted for this graph."],
        )

    if not points:
        return unavailable("No numeric X-Y pairs")
    bands = compute_regression_bands(
        points, params.confidence_level, REGRESSION_BAND_GRID_POINTS
    )
    if not bands.available or bands.slope is None or bands.intercept is None:
        return unavailable(bands.note or "Regression is not available.")

    observed_x = [point[0] for point in points]
    observed_y = [point[1] for point in points]
    xs_array = np.asarray(observed_x, dtype=float)
    fit = fit_linear(xs_array, np.asarray(observed_y, dtype=float))
    influence = compute_influence_diagnostics(fit, xs_array, None)
    standardized_threshold = influence.standardized_residual_threshold
    cooks_threshold = influence.cooks_distance_threshold
    assert standardized_threshold is not None and cooks_threshold is not None

    grid_x = [point.x for point in bands.points]
    figure = make_subplots(
        rows=3,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.08,
        row_heights=[0.5, 0.25, 0.25],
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
    marker = {
        "color": style.color,
        "size": style.point_size,
        "symbol": style.point_shape,
    }
    figure.add_trace(
        go.Scatter(
            x=observed_x,
            y=observed_y,
            mode="markers",
            name=scene.title,
            marker=marker,
            hovertemplate=(
                f"{escape_text(scene.title)}<br>X: %{{x}}<br>Y: %{{y}}<extra></extra>"
            ),
        ),
        row=1,
        col=1,
    )
    figure.add_trace(
        go.Scatter(
            x=observed_x,
            y=[point.standardized_residual for point in influence.points],
            mode="markers",
            name="Standardized residuals",
            marker=marker,
            hovertemplate=(
                "Standardized residual<br>X: %{x}<br>"
                "Standardized residual: %{y}<extra></extra>"
            ),
        ),
        row=2,
        col=1,
    )
    figure.add_trace(
        go.Scatter(
            x=observed_x,
            y=[point.cooks_distance for point in influence.points],
            mode="markers",
            name="Cook's distance",
            marker=marker,
            hovertemplate=(
                "Cook's distance<br>X: %{x}<br>Cook's distance: %{y}"
                "<extra></extra>"
            ),
        ),
        row=3,
        col=1,
    )
    threshold_color = "#b23a48"
    x_min = min(observed_x)
    x_max = max(observed_x)

    def threshold_shape(xref: str, yref: str, value: float) -> dict[str, Any]:
        return {
            "type": "line",
            "xref": xref,
            "yref": yref,
            "x0": x_min,
            "x1": x_max,
            "y0": value,
            "y1": value,
            "line": {"color": threshold_color, "width": 1.0, "dash": "dash"},
        }

    shapes: list[dict[str, Any]] = [
        {
            "type": "line",
            "xref": "x2",
            "yref": "y2",
            "x0": x_min,
            "x1": x_max,
            "y0": 0.0,
            "y1": 0.0,
            "line": {"color": "#6b7280", "width": 1.0, "dash": "dash"},
        },
        threshold_shape("x2", "y2", standardized_threshold),
        threshold_shape("x2", "y2", -standardized_threshold),
        threshold_shape("x3", "y3", cooks_threshold),
    ]
    layout = style_layout(style, showlegend=True, shapes=shapes)
    layout["margin"] = {"l": 70, "r": 30, "t": 80 if style.title else 60, "b": 75}
    layout["xaxis3"] = {
        "automargin": True,
        "title": {"text": escape_text(style.x_axis_title)},
    }
    layout["yaxis"] = {
        "automargin": True,
        "title": {"text": escape_text(style.y_axis_title)},
    }
    layout["yaxis2"] = {
        "automargin": True,
        "title": {"text": "Standardized residual"},
    }
    layout["yaxis3"] = {
        "automargin": True,
        "title": {"text": "Cook's distance"},
    }
    layout["annotations"] = [
        {
            "xref": "x2",
            "yref": "y2",
            "x": x_max,
            "y": standardized_threshold,
            "xanchor": "right",
            "yanchor": "bottom",
            "text": f"±{standardized_threshold:g}",
            "showarrow": False,
            "font": {"size": 11, "color": threshold_color},
        },
        {
            "xref": "x3",
            "yref": "y3",
            "x": x_max,
            "y": cooks_threshold,
            "xanchor": "right",
            "yanchor": "bottom",
            "text": f"Cook's D = {cooks_threshold:.4g}",
            "showarrow": False,
            "font": {"size": 11, "color": threshold_color},
        },
    ]
    graph_notes = (
        [f"Influence diagnostics: {influence.note}"] if influence.note else []
    )
    return BuiltXyFigure(
        figure=serialize_figure(figure, layout),
        series=[_series_result(scene, available=True, notes=notes)],
        notes=graph_notes,
    )


def _build_nonlinear_figure(scene: XySeriesScene, params: XyGraphParams) -> BuiltXyFigure:
    style = params.style
    notes = _row_notes(scene)

    def unavailable(note: str) -> BuiltXyFigure:
        return BuiltXyFigure(
            figure=serialize_figure(go.Figure(), continuous_layout(style)),
            series=[_series_result(scene, available=False, note=note, notes=notes)],
            notes=["No series could be plotted for this graph."],
        )

    equation = params.equation
    if equation is None:
        return unavailable("Nonlinear graphs require an equation.")
    points = scene.points
    if not points:
        return unavailable("No numeric X-Y pairs")
    observed_x = [point[0] for point in points]
    observed_y = [point[1] for point in points]
    fit = fit_nonlinear(
        np.asarray(observed_x, dtype=float),
        np.asarray(observed_y, dtype=float),
        equation,
        params.confidence_level,
    )
    if not fit.available:
        return unavailable(fit.note or "Curve fit is not available.")

    curve_x = [point[0] for point in fit.curve]
    curve_y = [point[1] for point in fit.curve]
    figure = go.Figure()
    figure.add_trace(
        go.Scatter(
            x=curve_x,
            y=curve_y,
            mode="lines",
            name=f"Fitted {fit.equation_label}",
            line={"color": style.color, "width": style.line_width},
            hovertemplate="Fitted curve<br>X: %{x}<br>Y: %{y}<extra></extra>",
        )
    )
    figure.add_trace(
        go.Scatter(
            x=observed_x,
            y=observed_y,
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
    )
    layout = continuous_layout(style, showlegend=True)
    graph_notes = [f"Curve fit: {fit.note}"] if fit.note else []
    return BuiltXyFigure(
        figure=serialize_figure(figure, layout),
        series=[_series_result(scene, available=True, notes=notes)],
        notes=graph_notes,
    )


def build_xy_figure(scenes: list[XySeriesScene], params: XyGraphParams) -> BuiltXyFigure:
    """Build a scatter, line, regression, or nonlinear figure from XY scenes."""
    if params.graph_type == "regression":
        return _build_regression_figure(scenes[0], params)
    if params.graph_type == "nonlinear":
        return _build_nonlinear_figure(scenes[0], params)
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
