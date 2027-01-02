"""Plotly figure builders for Column table graphs."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import plotly.graph_objects as go
from scipy import stats as scipy_stats

from app.graphs.brackets import EffectSizeInterval, RankDifferenceInterval
from app.graphs.column_distribution_figures import build_histogram_figure, build_qq_figure
from app.graphs.common import (
    BuiltFigure,
    bar_error,
    category_layout,
    column_result,
    escape_text,
    format_number,
    line_shape,
    parsed_notes,
    rgba,
    serialize_figure,
)
from app.graphs.effect_size_figures import build_effect_size_figure
from app.graphs.models import (
    ColumnGraphParams,
    FigurePayload,
    GraphColumnResult,
    GraphInputError,
    SignificanceBracket,
)
from app.graphs.rank_interval_figures import build_rank_interval_figure
from app.graphs.scene import ColumnScene
from app.graphs.significance import render_significance_brackets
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
        figure=serialize_figure(figure, category_layout(params.style, titles)),
        columns=results,
        notes=[],
    )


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
            error, error_notes = bar_error(scene.stats, params.error_bar)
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
            label = f"{params.bar_statistic} = {format_number(bar_value)}, n = {scene.stats.n}"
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
        figure=serialize_figure(figure, category_layout(params.style, titles)),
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
        figure=serialize_figure(figure, category_layout(params.style, titles, shapes=shapes)),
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
        figure=serialize_figure(figure, category_layout(params.style, titles)),
        columns=results,
        notes=[],
    )


def _bracket_tops(scenes: list[ColumnScene], params: ColumnGraphParams) -> list[float | None]:
    tops: list[float | None] = []
    for scene in scenes:
        values = scene.parsed.values
        if not values:
            tops.append(None)
            continue
        top = max(values)
        if params.graph_type == "bar":
            bar_value = scene.stats.mean if params.bar_statistic == "mean" else scene.stats.median
            if bar_value is not None and math.isfinite(bar_value):
                error = 0.0
                if params.error_bar != "none":
                    error_value, _ = bar_error(scene.stats, params.error_bar)
                    if error_value is not None and math.isfinite(error_value):
                        error = error_value
                top = max(top, bar_value + error)
        tops.append(top)
    return tops


def _with_brackets(
    built: BuiltFigure,
    scenes: list[ColumnScene],
    params: ColumnGraphParams,
    brackets: list[SignificanceBracket],
) -> BuiltFigure:
    assert brackets
    render = render_significance_brackets(
        brackets,
        [scene.title for scene in scenes],
        _bracket_tops(scenes, params),
        params.style,
        mins=[min(scene.parsed.values) if scene.parsed.values else None for scene in scenes],
        include_zero=params.graph_type == "bar",
        graph_label="graph",
    )
    notes = [*built.notes, *render.notes]
    if not render.shapes and not render.annotations:
        return BuiltFigure(figure=built.figure, columns=built.columns, notes=notes)

    layout = dict(built.figure.layout)
    shapes = list(layout.get("shapes") or [])
    shapes.extend(render.shapes)
    if shapes:
        layout["shapes"] = shapes
    annotations = list(layout.get("annotations") or [])
    annotations.extend(render.annotations)
    if annotations:
        layout["annotations"] = annotations
    if render.y_range is not None:
        yaxis = dict(layout.get("yaxis") or {})
        yaxis["range"] = list(render.y_range)
        layout["yaxis"] = yaxis
    return BuiltFigure(
        figure=FigurePayload(data=built.figure.data, layout=layout),
        columns=built.columns,
        notes=notes,
    )


def build_column_figure(
    scenes: list[ColumnScene],
    params: ColumnGraphParams,
    brackets: list[SignificanceBracket],
    effect_sizes: list[EffectSizeInterval],
    rank_intervals: list[RankDifferenceInterval],
) -> BuiltFigure:
    """Dispatch to the pure figure builder for the requested column graph type."""
    if params.graph_type == "dot":
        built = _build_dot(scenes, params)
    elif params.graph_type == "bar":
        built = _build_bar(scenes, params)
    elif params.graph_type == "box":
        built = _build_box(scenes, params)
    elif params.graph_type == "effect-size":
        payload, notes = build_effect_size_figure(
            effect_sizes,
            params.style,
            significance_brackets=params.significance_brackets,
            bracket_source=params.bracket_source,
        )
        built = BuiltFigure(
            figure=payload,
            columns=[
                column_result(
                    scene,
                    available=bool(scene.parsed.values),
                    note=None if scene.parsed.values else "No numeric values",
                )
                for scene in scenes
            ],
            notes=notes,
        )
    elif params.graph_type == "rank-interval":
        payload, notes = build_rank_interval_figure(
            rank_intervals,
            params.style,
            significance_brackets=params.significance_brackets,
            bracket_source=params.bracket_source,
        )
        built = BuiltFigure(
            figure=payload,
            columns=[
                column_result(
                    scene,
                    available=bool(scene.parsed.values),
                    note=None if scene.parsed.values else "No numeric values",
                )
                for scene in scenes
            ],
            notes=notes,
        )
    elif params.graph_type == "qq":
        if brackets or params.bracket_source is not None:
            raise GraphInputError(
                "Significance brackets are only supported for dot, bar, box, and violin graphs."
            )
        built = build_qq_figure(scenes, params)
    elif params.graph_type == "histogram":
        if brackets or params.bracket_source is not None:
            raise GraphInputError(
                "Significance brackets are only supported for dot, bar, box, and violin graphs."
            )
        built = build_histogram_figure(scenes, params)
    else:
        built = _build_violin(scenes, params)
    if brackets and params.graph_type not in {"effect-size", "rank-interval"}:
        built = _with_brackets(built, scenes, params, brackets)
    if not any(column.available for column in built.columns):
        return BuiltFigure(
            figure=built.figure,
            columns=built.columns,
            notes=[*built.notes, "No columns could be plotted for this graph."],
        )
    return built
