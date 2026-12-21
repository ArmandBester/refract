"""Plotly figure builders for Column table graphs."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import plotly.graph_objects as go
from scipy import stats as scipy_stats

from app.graphs.column_common import (
    BuiltFigure,
    column_result,
    escape_text,
    figure_payload,
    format_number,
    line_shape,
    parsed_notes,
    rgba,
)
from app.graphs.models import ColumnGraphParams, GraphColumnResult
from app.graphs.scene import ColumnScene
from app.stats.column_data import power_of_two_scale

__all__ = ["BuiltFigure", "build_column_figure"]

_BOX_HALF_WIDTH = 0.28
_WHISKER_CAP_HALF_WIDTH = 0.1
_VIOLIN_MAX_HALF_WIDTH = 0.35
_VIOLIN_MEDIAN_MIN_HALF_WIDTH = 0.04
_VIOLIN_GRID_POINTS = 65


def _build_dot(scenes: list[ColumnScene], params: ColumnGraphParams) -> BuiltFigure:
    style = params.style
    titles = [scene.title for scene in scenes]
    figure = go.Figure()
    results: list[GraphColumnResult] = []

    for position, scene in enumerate(scenes):
        notes = parsed_notes(scene)
        values = scene.parsed.values
        if not values:
            results.append(
                column_result(
                    scene,
                    available=False,
                    note="No numeric values",
                    notes=notes,
                )
            )
            continue
        figure.add_trace(
            go.Scatter(
                x=[float(position)] * len(values),
                y=list(values),
                mode="markers",
                name=scene.title,
                marker={
                    "color": style.color,
                    "size": style.point_size,
                    "symbol": style.point_shape,
                },
                hovertemplate=(f"{escape_text(scene.title)}<br>Value: %{{y}}<extra></extra>"),
            )
        )
        results.append(column_result(scene, available=True, notes=notes))

    return BuiltFigure(
        figure=figure_payload(figure, params, titles),
        columns=results,
        notes=[],
    )


def _bar_error(scene: ColumnScene, params: ColumnGraphParams) -> tuple[float | None, list[str]]:
    notes: list[str] = []
    stats = scene.stats
    error: float | None
    if params.error_bar == "sd":
        error = stats.sd
    elif params.error_bar == "sem":
        error = stats.sem
    elif params.error_bar == "ci":
        if stats.ci_lower is None or stats.ci_upper is None:
            error = None
        else:
            error = (stats.ci_upper - stats.ci_lower) / 2.0
    else:
        return None, notes
    if error is None or not math.isfinite(error) or error < 0:
        notes.append("Error bar could not be computed for this column.")
        return None, notes
    return error, notes


def _build_bar(scenes: list[ColumnScene], params: ColumnGraphParams) -> BuiltFigure:
    style = params.style
    titles = [scene.title for scene in scenes]
    figure = go.Figure()
    results: list[GraphColumnResult] = []

    for position, scene in enumerate(scenes):
        notes = parsed_notes(scene)
        values = scene.parsed.values
        if not values:
            results.append(
                column_result(
                    scene,
                    available=False,
                    note="No numeric values",
                    notes=notes,
                )
            )
            continue
        bar_value = scene.stats.mean if params.bar_statistic == "mean" else scene.stats.median
        if bar_value is None or not math.isfinite(bar_value):
            results.append(
                column_result(
                    scene,
                    available=False,
                    note="Bar summary could not be computed for these data",
                    notes=notes,
                )
            )
            continue

        error: float | None = None
        if params.error_bar != "none":
            error, error_notes = _bar_error(scene, params)
            notes.extend(error_notes)

        trace_args: dict[str, Any] = {
            "x": [float(position)],
            "y": [bar_value],
            "name": scene.title,
            "marker": {"color": style.color},
            "width": 0.6,
        }
        if error is not None:
            trace_args["error_y"] = {
                "type": "data",
                "array": [error],
                "visible": True,
                "color": style.color,
            }
        if params.show_labels:
            label = f"{params.bar_statistic} = {format_number(bar_value)}, n = {len(values)}"
            trace_args["text"] = [label]
            trace_args["textposition"] = "outside"
            trace_args["cliponaxis"] = False
            trace_args["hovertemplate"] = (
                f"{escape_text(scene.title)}<br>{escape_text(label)}<extra></extra>"
            )
        else:
            trace_args["hovertemplate"] = (
                f"{escape_text(scene.title)}<br>Value: %{{y}}<extra></extra>"
            )
        figure.add_trace(go.Bar(**trace_args))
        results.append(column_result(scene, available=True, notes=notes))

    return BuiltFigure(
        figure=figure_payload(figure, params, titles),
        columns=results,
        notes=[],
    )


def _box_geometry(
    scene: ColumnScene,
) -> tuple[float, float, float, float, float, list[float]] | None:
    values = scene.parsed.values
    if not values:
        return None
    stats = scene.stats
    q1, median, q3 = stats.q1, stats.median, stats.q3
    if (
        q1 is None
        or median is None
        or q3 is None
        or not (math.isfinite(q1) and math.isfinite(median) and math.isfinite(q3))
    ):
        return None
    minimum = min(values)
    maximum = max(values)
    iqr = q3 - q1
    with np.errstate(over="ignore", invalid="ignore"):
        lower_fence = float(np.float64(q1) - np.float64(1.5) * np.float64(iqr))
        upper_fence = float(np.float64(q3) + np.float64(1.5) * np.float64(iqr))
    if not math.isfinite(lower_fence):
        lower_fence = minimum
    if not math.isfinite(upper_fence):
        upper_fence = maximum
    inliers = [value for value in values if lower_fence <= value <= upper_fence]
    if not inliers:
        inliers = values
    outliers = sorted(value for value in values if not (lower_fence <= value <= upper_fence))
    return q1, median, q3, min(inliers), max(inliers), outliers


def _build_box(scenes: list[ColumnScene], params: ColumnGraphParams) -> BuiltFigure:
    style = params.style
    titles = [scene.title for scene in scenes]
    figure = go.Figure()
    shapes: list[dict[str, Any]] = []
    results: list[GraphColumnResult] = []

    for position, scene in enumerate(scenes):
        notes = parsed_notes(scene)
        geometry = _box_geometry(scene)
        if geometry is None:
            results.append(
                column_result(
                    scene,
                    available=False,
                    note=(
                        "No numeric values"
                        if not scene.parsed.values
                        else "Box statistics could not be computed for these data"
                    ),
                    notes=notes,
                )
            )
            continue
        q1, median, q3, low, high, outliers = geometry
        center = float(position)
        left = center - _BOX_HALF_WIDTH
        right = center + _BOX_HALF_WIDTH
        cap_left = center - _WHISKER_CAP_HALF_WIDTH
        cap_right = center + _WHISKER_CAP_HALF_WIDTH

        if low < q1:
            shapes.append(line_shape(center, center, low, q1, style.color))
            shapes.append(line_shape(cap_left, cap_right, low, low, style.color))
        if high > q3:
            shapes.append(line_shape(center, center, q3, high, style.color))
            shapes.append(line_shape(cap_left, cap_right, high, high, style.color))

        figure.add_trace(
            go.Scatter(
                x=[left, right, right, left, left],
                y=[q1, q1, q3, q3, q1],
                mode="lines",
                name=scene.title,
                fill="toself",
                fillcolor=rgba(style.color, 0.25),
                line={"color": style.color, "width": 1.5},
                hoverinfo="skip",
                showlegend=False,
            )
        )
        figure.add_trace(
            go.Scatter(
                x=[left, right],
                y=[median, median],
                mode="lines",
                name=scene.title,
                line={"color": style.color, "width": 3.0},
                hoverinfo="skip",
                showlegend=False,
            )
        )
        if outliers:
            figure.add_trace(
                go.Scatter(
                    x=[center] * len(outliers),
                    y=outliers,
                    mode="markers",
                    name=scene.title,
                    marker={
                        "color": style.color,
                        "size": style.point_size,
                        "symbol": style.point_shape,
                    },
                    hovertemplate=(f"{escape_text(scene.title)}<br>Outlier: %{{y}}<extra></extra>"),
                    showlegend=False,
                )
            )
        results.append(column_result(scene, available=True, notes=notes))

    return BuiltFigure(
        figure=figure_payload(figure, params, titles, shapes),
        columns=results,
        notes=[],
    )


def _violin_geometry(
    scene: ColumnScene,
) -> tuple[np.ndarray, np.ndarray, float, float] | None:
    values = scene.parsed.values
    if len(values) < 2:
        return None
    minimum = min(values)
    maximum = max(values)
    if minimum == maximum:
        return None
    scale = power_of_two_scale(max(abs(minimum), abs(maximum)))
    scaled = np.asarray(values, dtype=float) / scale
    try:
        kde = scipy_stats.gaussian_kde(scaled)
    except (ValueError, np.linalg.LinAlgError):
        return None
    grid_scaled = np.linspace(minimum / scale, maximum / scale, _VIOLIN_GRID_POINTS)
    try:
        density = np.asarray(kde(grid_scaled), dtype=float)
    except (ValueError, np.linalg.LinAlgError):
        return None
    if not bool(np.all(np.isfinite(density))):
        return None
    max_density = float(np.max(density))
    if max_density <= 0.0:
        return None
    grid = grid_scaled * scale
    if not bool(np.all(np.isfinite(grid))):
        return None
    half_widths = _VIOLIN_MAX_HALF_WIDTH * density / max_density

    median = scene.stats.median
    if median is None or not math.isfinite(median):
        median = float(np.median(values))
    try:
        density_at_median = float(kde(np.asarray([median / scale], dtype=float))[0])
    except (ValueError, np.linalg.LinAlgError):
        density_at_median = 0.0
    if not math.isfinite(density_at_median) or density_at_median < 0.0:
        density_at_median = 0.0
    median_half_width = max(
        _VIOLIN_MEDIAN_MIN_HALF_WIDTH,
        _VIOLIN_MAX_HALF_WIDTH * density_at_median / max_density,
    )
    return grid, half_widths, median, median_half_width


def _build_violin(scenes: list[ColumnScene], params: ColumnGraphParams) -> BuiltFigure:
    style = params.style
    titles = [scene.title for scene in scenes]
    figure = go.Figure()
    results: list[GraphColumnResult] = []

    for position, scene in enumerate(scenes):
        notes = parsed_notes(scene)
        values = scene.parsed.values
        if not values:
            results.append(
                column_result(
                    scene,
                    available=False,
                    note="No numeric values",
                    notes=notes,
                )
            )
            continue
        if len(values) < 2:
            results.append(
                column_result(
                    scene,
                    available=False,
                    note="Violin requires at least 2 numeric values",
                    notes=notes,
                )
            )
            continue
        if min(values) == max(values):
            results.append(
                column_result(
                    scene,
                    available=False,
                    note="Violin density requires variable data",
                    notes=notes,
                )
            )
            continue
        geometry = _violin_geometry(scene)
        if geometry is None:
            results.append(
                column_result(
                    scene,
                    available=False,
                    note="Violin density could not be computed for these data",
                    notes=notes,
                )
            )
            continue
        grid, half_widths, median, median_half_width = geometry
        center = float(position)
        left = center - half_widths
        right = center + half_widths
        polygon_x = [
            *[float(value) for value in left],
            *[float(value) for value in right[::-1]],
            float(left[0]),
        ]
        polygon_y = [
            *[float(value) for value in grid],
            *[float(value) for value in grid[::-1]],
            float(grid[0]),
        ]
        figure.add_trace(
            go.Scatter(
                x=polygon_x,
                y=polygon_y,
                mode="lines",
                name=scene.title,
                fill="toself",
                fillcolor=rgba(style.color, 0.25),
                line={"color": style.color, "width": 1.5},
                hoverinfo="skip",
                showlegend=False,
            )
        )
        figure.add_trace(
            go.Scatter(
                x=[center - median_half_width, center + median_half_width],
                y=[median, median],
                mode="lines",
                name=scene.title,
                line={"color": style.color, "width": 2.5},
                hoverinfo="skip",
                showlegend=False,
            )
        )
        results.append(column_result(scene, available=True, notes=notes))

    return BuiltFigure(
        figure=figure_payload(figure, params, titles),
        columns=results,
        notes=[],
    )


def build_column_figure(scenes: list[ColumnScene], params: ColumnGraphParams) -> BuiltFigure:
    """Dispatch to the pure figure builder for the requested column graph type."""
    if params.graph_type == "dot":
        built = _build_dot(scenes, params)
    elif params.graph_type == "bar":
        built = _build_bar(scenes, params)
    elif params.graph_type == "box":
        built = _build_box(scenes, params)
    else:
        built = _build_violin(scenes, params)
    if not any(column.available for column in built.columns):
        return BuiltFigure(
            figure=built.figure,
            columns=built.columns,
            notes=[*built.notes, "No columns could be plotted for this graph."],
        )
    return built
