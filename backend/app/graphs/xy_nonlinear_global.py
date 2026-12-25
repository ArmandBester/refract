"""Plotly figure builder for shared-parameter global nonlinear XY graphs."""

from __future__ import annotations

from typing import Any

import numpy as np
from plotly.subplots import make_subplots

from app.graphs.common import escape_text, serialize_figure, style_layout
from app.graphs.models import XyGraphParams
from app.graphs.scene import XySeriesScene
from app.graphs.xy_figure_common import (
    BuiltXyFigure,
    add_band,
    band_label,
    curve_trace,
    interpolation_traces,
    point_trace,
    residual_threshold_shapes,
    residual_trace,
    resolve_series_style,
    row_notes,
    series_result,
    unavailable_figure,
)
from app.stats.nonlinear_regression_global import fit_global_nonlinear
from app.stats.nonlinear_regression_global_helpers import YSeriesData
from app.stats.nonlinear_regression_weights import domain_out_note, weighted_out_note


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
        interpolation_y=params.interpolation_y,
        weight_by=params.weight_by,
        custom_equation=params.custom_equation,
    )
    fit = computation.fit
    if not fit.available:
        return unavailable_figure(scenes, params, fit.note or "Curve fit is not available.")

    y_count = len(scenes)
    rows = 1 + y_count
    figure = make_subplots(
        rows=rows,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.08,
        row_heights=[0.5] + [0.5 / y_count] * y_count,
    )
    level = band_label(params.confidence_level)
    for series_index, (scene, y_result) in enumerate(
        zip(scenes, computation.y_results, strict=True)
    ):
        resolved = resolve_series_style(style, series_index)
        grid_x = [point.x for point in y_result.curve]
        curve_y = [point.y for point in y_result.curve]
        if y_result.prediction_band:
            add_band(
                figure,
                [point.x for point in y_result.prediction_band],
                [point.lower for point in y_result.prediction_band],
                [point.upper for point in y_result.prediction_band],
                name=f"{level} prediction band: {escape_text(scene.title)}",
                color=resolved.color,
                alpha=0.12,
            )
        if y_result.confidence_band:
            add_band(
                figure,
                [point.x for point in y_result.confidence_band],
                [point.lower for point in y_result.confidence_band],
                [point.upper for point in y_result.confidence_band],
                name=f"{level} confidence band: {escape_text(scene.title)}",
                color=resolved.color,
                alpha=0.28,
            )
        figure.add_trace(
            curve_trace(
                grid_x,
                curve_y,
                name=f"Fitted {escape_text(scene.title)}: {fit.equation_label}",
                style=style,
                series_index=series_index,
            ),
            row=1,
            col=1,
        )
        figure.add_trace(
            point_trace(scene, style=style, series_index=series_index),
            row=1,
            col=1,
        )
        for trace in interpolation_traces(
            y_result.interpolations,
            style=style,
            series_index=series_index,
            name_prefix=f"Interpolated {escape_text(scene.title)}: Y = ",
        ):
            figure.add_trace(trace, row=1, col=1)

    shapes: list[dict[str, Any]] = []
    annotations: list[dict[str, Any]] = []
    for series_index, (scene, y_result) in enumerate(
        zip(scenes, computation.y_results, strict=True)
    ):
        row = series_index + 2
        residual_x = [point.x for point in y_result.residual_points]
        residual_y = [point.standardized_residual for point in y_result.residual_points]
        figure.add_trace(
            residual_trace(
                residual_x,
                residual_y,
                name=f"{escape_text(scene.title)}: standardized residuals",
                style=style,
                series_index=series_index,
            ),
            row=row,
            col=1,
        )
        row_shapes, row_annotations = residual_threshold_shapes(
            min(residual_x), max(residual_x), f"x{row}", f"y{row}"
        )
        shapes.extend(row_shapes)
        annotations.extend(row_annotations)

    layout = style_layout(style, showlegend=True, shapes=shapes)
    layout["margin"] = {
        "l": 70,
        "r": 30,
        "t": 80 if style.title else 60,
        "b": 75,
    }
    layout["xaxis"] = {
        "automargin": True,
        "title": {"text": escape_text(style.x_axis_title)},
    }
    layout["yaxis"] = {
        "automargin": True,
        "title": {"text": escape_text(style.y_axis_title)},
    }
    for index, scene in enumerate(scenes, start=2):
        layout[f"yaxis{index}"] = {
            "automargin": True,
            "title": {"text": f"Standardized residual: {escape_text(scene.title)}"},
        }
    layout[f"xaxis{rows}"] = {
        "automargin": True,
        "title": {"text": escape_text(style.x_axis_title)},
    }
    layout["annotations"] = annotations
    graph_notes = [f"Curve fit: {fit.note}"] if fit.note else []
    series_results = []
    for scene, y_result in zip(scenes, computation.y_results, strict=True):
        notes = row_notes(scene)
        if y_result.weighted_out_pairs > 0:
            notes.append(weighted_out_note(y_result.weighted_out_pairs))
        if y_result.domain_out_pairs > 0 and params.equation is not None:
            notes.append(domain_out_note(y_result.domain_out_pairs, params.equation))
        series_results.append(series_result(scene, available=True, notes=notes))
    return BuiltXyFigure(
        figure=serialize_figure(figure, layout),
        series=series_results,
        notes=graph_notes,
    )


__all__ = ["build_nonlinear_global_figure"]
