"""Plotly figure builder for shared-parameter global nonlinear XY graphs."""

from __future__ import annotations

import numpy as np
import plotly.graph_objects as go

from app.graphs.common import continuous_layout, escape_text, serialize_figure
from app.graphs.models import XyGraphParams
from app.graphs.scene import XySeriesScene
from app.graphs.xy_figure_common import (
    BuiltXyFigure,
    curve_trace,
    point_trace,
    row_notes,
    series_result,
    unavailable_figure,
)
from app.stats.nonlinear_regression_global import fit_global_nonlinear
from app.stats.nonlinear_regression_global_helpers import YSeriesData


def _global_series_data(scene: XySeriesScene) -> YSeriesData:
    points = scene.points
    return YSeriesData(
        column_index=scene.column_index,
        title=scene.title,
        xs=np.asarray([point[0] for point in points], dtype=float),
        ys=np.asarray([point[1] for point in points], dtype=float),
        n_pairs=len(points),
        missing_pairs=scene.missing,
        non_numeric_pairs=scene.non_numeric,
    )


def build_nonlinear_global_figure(
    scenes: list[XySeriesScene], params: XyGraphParams, x_title: str
) -> BuiltXyFigure:
    style = params.style
    equation = params.equation
    assert equation is not None
    computation = fit_global_nonlinear(
        equation=equation,
        confidence_level=params.confidence_level,
        initial_values=params.initial_values,
        fixed_values=params.fixed_values,
        bounds=params.bounds,
        shared_parameters=params.shared_parameters or [],
        x_title=x_title,
        series=[_global_series_data(scene) for scene in scenes],
    )
    fit = computation.fit
    if not fit.available:
        return unavailable_figure(
            scenes, params, fit.note or "Curve fit is not available."
        )

    figure = go.Figure()
    for scene, y_result in zip(scenes, computation.y_results, strict=True):
        figure.add_trace(
            curve_trace(
                [point.x for point in y_result.curve],
                [point.y for point in y_result.curve],
                name=f"Fitted {escape_text(scene.title)}: {fit.equation_label}",
                style=style,
            )
        )
        figure.add_trace(point_trace(scene, style=style))
    layout = continuous_layout(style, showlegend=True)
    graph_notes = [f"Curve fit: {fit.note}"] if fit.note else []
    return BuiltXyFigure(
        figure=serialize_figure(figure, layout),
        series=[
            series_result(scene, available=True, notes=row_notes(scene))
            for scene in scenes
        ],
        notes=graph_notes,
    )


__all__ = ["build_nonlinear_global_figure"]
