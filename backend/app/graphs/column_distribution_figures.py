"""Plotly figure builders for Column QQ and frequency-histogram graphs."""

from __future__ import annotations

import math

import plotly.graph_objects as go

from app.graphs.common import (
    BuiltFigure,
    column_result,
    continuous_layout,
    escape_text,
    parsed_notes,
    rgba,
    serialize_figure,
)
from app.graphs.models import ColumnGraphParams, GraphColumnResult
from app.graphs.scene import ColumnScene

__all__ = ["build_histogram_figure", "build_qq_figure"]

_CONSTANT_HISTOGRAM_WIDTH = 1.0
_HISTOGRAM_FILL_ALPHA = 0.55


def _normal_reference(
    scene: ColumnScene,
) -> tuple[list[float], list[float]] | None:
    points = scene.stats.qq
    mean = scene.stats.mean
    sd = scene.stats.sd
    if (
        len(points) < 2
        or mean is None
        or sd is None
        or not (math.isfinite(mean) and math.isfinite(sd))
        or sd <= 0.0
    ):
        return None
    xs = [points[0].theoretical, points[-1].theoretical]
    ys = [mean + sd * x for x in xs]
    if not all(math.isfinite(value) for value in ys):
        return None
    return xs, ys


def build_qq_figure(scenes: list[ColumnScene], params: ColumnGraphParams) -> BuiltFigure:
    """Plot theoretical normal quantiles against sample values per column."""
    style = params.style
    figure = go.Figure()
    results: list[GraphColumnResult] = []

    for scene in scenes:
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
                    note="QQ plot requires at least 2 numeric values",
                    notes=notes,
                )
            )
            continue
        points = scene.stats.qq
        if not points:
            results.append(
                column_result(
                    scene,
                    available=False,
                    note="QQ plot requires variable data",
                    notes=notes,
                )
            )
            continue
        figure.add_trace(
            go.Scatter(
                x=[point.theoretical for point in points],
                y=[point.sample for point in points],
                mode="markers",
                name=scene.title,
                marker={
                    "color": style.color,
                    "size": style.point_size,
                    "symbol": style.point_shape,
                },
                hovertemplate=(
                    f"{escape_text(scene.title)}<br>Theoretical: %{{x:.4g}}"
                    "<br>Sample: %{y:.4g}<extra></extra>"
                ),
            )
        )
        reference = _normal_reference(scene)
        if reference is not None:
            ref_x, ref_y = reference
            figure.add_trace(
                go.Scatter(
                    x=ref_x,
                    y=ref_y,
                    mode="lines",
                    name=scene.title,
                    line={"color": style.color, "width": 1.5, "dash": "dash"},
                    hoverinfo="skip",
                    showlegend=False,
                )
            )
        results.append(column_result(scene, available=True, notes=notes))

    return BuiltFigure(
        figure=serialize_figure(figure, continuous_layout(style, showlegend=True)),
        columns=results,
        notes=[],
    )


def build_histogram_figure(scenes: list[ColumnScene], params: ColumnGraphParams) -> BuiltFigure:
    """Plot backend-computed equal-width frequency bins per column."""
    style = params.style
    figure = go.Figure()
    results: list[GraphColumnResult] = []

    for scene in scenes:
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
        frequency = scene.stats.frequency
        if not frequency:
            results.append(
                column_result(
                    scene,
                    available=False,
                    note="Frequency distribution could not be computed for these data",
                    notes=notes,
                )
            )
            continue

        centers: list[float] = []
        widths: list[float] = []
        counts: list[int] = []
        if len(frequency) == 1 and frequency[0].lower == frequency[0].upper:
            centers = [frequency[0].lower]
            widths = [_CONSTANT_HISTOGRAM_WIDTH]
            counts = [frequency[0].count]
            notes.append("All values are identical; plotted as a single bin.")
        else:
            for frequency_bin in frequency:
                width = frequency_bin.upper - frequency_bin.lower
                center = frequency_bin.lower + width / 2.0
                if not (math.isfinite(width) and width > 0.0 and math.isfinite(center)):
                    break
                centers.append(center)
                widths.append(width)
                counts.append(frequency_bin.count)
            if len(centers) != len(frequency):
                results.append(
                    column_result(
                        scene,
                        available=False,
                        note="Frequency bins could not be plotted for these data",
                        notes=notes,
                    )
                )
                continue

        figure.add_trace(
            go.Bar(
                x=centers,
                y=counts,
                width=widths,
                name=scene.title,
                marker={
                    "color": rgba(style.color, _HISTOGRAM_FILL_ALPHA),
                    "line": {"color": style.color, "width": 1.0},
                },
                hovertemplate=(f"{escape_text(scene.title)}<br>Count: %{{y}}<extra></extra>"),
            )
        )
        results.append(column_result(scene, available=True, notes=notes))

    return BuiltFigure(
        figure=serialize_figure(figure, continuous_layout(style, showlegend=True)),
        columns=results,
        notes=[],
    )
