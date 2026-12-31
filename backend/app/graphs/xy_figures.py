"""Plotly figure builder for XY table scatter and line graphs."""

from __future__ import annotations

from typing import Any

import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from app.graphs.common import (
    continuous_layout,
    escape_text,
    serialize_figure,
    style_layout,
)
from app.graphs.models import GraphSeriesResult, XyGraphParams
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
from app.graphs.xy_nonlinear_global import build_nonlinear_global_figure
from app.stats.nonlinear_regression_fit import fit_nonlinear
from app.stats.nonlinear_regression_weights import domain_out_note, weighted_out_note
from app.stats.simple_linear_regression_bands import (
    REGRESSION_BAND_GRID_POINTS,
    compute_regression_bands,
)
from app.stats.simple_linear_regression_fit import fit_linear
from app.stats.simple_linear_regression_influence import (
    compute_influence_diagnostics,
)

__all__ = ["BuiltXyFigure", "build_xy_figure"]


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


def _has_flagged_points(influence: Any) -> bool:
    """Return whether any influence diagnostic flags a point."""
    return any(
        point.standardized_residual_flagged
        or point.cooks_distance_flagged
        or point.leverage_flagged
        for point in influence.points
    )


def _build_regression_figure(scene: XySeriesScene, params: XyGraphParams) -> BuiltXyFigure:
    style = params.style
    notes = row_notes(scene)
    points = scene.points

    if not points:
        return unavailable_figure([scene], params, "No numeric X-Y pairs")
    bands = compute_regression_bands(points, params.confidence_level, REGRESSION_BAND_GRID_POINTS)
    if not bands.available or bands.slope is None or bands.intercept is None:
        return unavailable_figure([scene], params, bands.note or "Regression is not available.")

    observed_x = [point[0] for point in points]
    observed_y = [point[1] for point in points]
    xs_array = np.asarray(observed_x, dtype=float)
    fit = fit_linear(xs_array, np.asarray(observed_y, dtype=float))
    influence = compute_influence_diagnostics(fit, xs_array, None)
    standardized_threshold = influence.standardized_residual_threshold
    cooks_threshold = influence.cooks_distance_threshold
    assert standardized_threshold is not None and cooks_threshold is not None

    flagged_indices = [
        index
        for index, point in enumerate(influence.points, start=1)
        if point.standardized_residual_flagged
        or point.cooks_distance_flagged
        or point.leverage_flagged
    ]
    refit_fit = None
    refit_notes: list[str] = []
    cumulative_omitted: list[int] = []
    if params.refit_omitting_flagged:
        if not flagged_indices:
            refit_notes.append("No points are flagged; refit omitted.")
        else:
            current_xs = list(observed_x)
            current_ys = list(observed_y)
            current_influence = influence
            current_indices = list(range(len(observed_x)))
            rounds = 0
            last_refit_notes: list[str] = []
            while rounds < params.refit_max_rounds:
                omitted_local = [
                    index
                    for index, point in enumerate(current_influence.points, start=1)
                    if point.standardized_residual_flagged
                    or point.cooks_distance_flagged
                    or point.leverage_flagged
                ]
                if not omitted_local:
                    break
                omitted_original = [current_indices[index - 1] + 1 for index in omitted_local]
                cumulative_omitted = sorted(
                    set(cumulative_omitted + omitted_original)
                )
                omitted_set = set(omitted_local)
                keep_local = [
                    index for index in range(len(current_xs)) if (index + 1) not in omitted_set
                ]
                if len(keep_local) < 2:
                    refit_notes.append(
                        "Refit not possible: fewer than two points remain after "
                        "omitting flagged points."
                    )
                    break
                refit_xs = np.asarray(
                    [current_xs[index] for index in keep_local], dtype=float
                )
                refit_ys = np.asarray(
                    [current_ys[index] for index in keep_local], dtype=float
                )
                try:
                    candidate_fit = fit_linear(refit_xs, refit_ys)
                except (ZeroDivisionError, ValueError):
                    candidate_fit = None
                rounds += 1
                current_indices = [current_indices[index] for index in keep_local]
                current_xs = [current_xs[index] for index in keep_local]
                current_ys = [current_ys[index] for index in keep_local]
                if candidate_fit is None:
                    refit_fit = None
                    refit_notes.append("Refit could not be computed for the remaining points.")
                    break
                refit_fit = candidate_fit
                current_influence = compute_influence_diagnostics(
                    candidate_fit,
                    np.asarray(current_xs, dtype=float),
                    None,
                )
                last_refit_notes = []
                if rounds >= params.refit_max_rounds and _has_flagged_points(
                    current_influence
                ):
                    last_refit_notes.append(
                        f"Refit stopped after reaching the round cap of "
                        f"{params.refit_max_rounds}."
                    )
            if refit_fit is not None:
                omitted_text = ", ".join(str(index) for index in cumulative_omitted)
                refit_notes.append(f"Refit omitting flagged points {omitted_text}.")
                if rounds > 1:
                    refit_notes.append(f"Refit completed in {rounds} round(s).")
                refit_notes.extend(last_refit_notes)
            flagged_indices = cumulative_omitted or flagged_indices

    grid_x = [point.x for point in bands.points]
    figure = make_subplots(
        rows=3,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.08,
        row_heights=[0.5, 0.25, 0.25],
    )
    label = band_label(params.confidence_level)
    add_band(
        figure,
        grid_x,
        [point.prediction_lower for point in bands.points],
        [point.prediction_upper for point in bands.points],
        name=f"{label} prediction band",
        color=style.color,
        alpha=0.12,
    )
    add_band(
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
    if params.refit_omitting_flagged and refit_fit is not None:
        refit_grid = np.linspace(
            min(observed_x), max(observed_x), REGRESSION_BAND_GRID_POINTS
        )
        figure.add_trace(
            go.Scatter(
                x=[float(value) for value in refit_grid],
                y=[
                    float(refit_fit.intercept + refit_fit.slope * value)
                    for value in refit_grid
                ],
                mode="lines",
                name="Refit line",
                line={
                    "color": style.color,
                    "width": style.line_width,
                    "dash": "dash",
                },
                hovertemplate="Refit line<br>X: %{x}<br>Y: %{y}<extra></extra>",
            ),
            row=1,
            col=1,
        )
    if params.refit_omitting_flagged and flagged_indices:
        omitted_set = set(flagged_indices)
        marker = {
            "color": [
                "#b23a48" if (index + 1) in omitted_set else style.color
                for index in range(len(observed_x))
            ],
            "size": style.point_size,
            "symbol": [
                "x" if (index + 1) in omitted_set else style.point_shape
                for index in range(len(observed_x))
            ],
        }
    else:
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
            hovertemplate=(f"{escape_text(scene.title)}<br>X: %{{x}}<br>Y: %{{y}}<extra></extra>"),
        ),
        row=1,
        col=1,
    )
    figure.add_trace(
        residual_trace(
            observed_x,
            [point.standardized_residual for point in influence.points],
            name="Standardized residuals",
            style=style,
            showlegend=True,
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
            hovertemplate=("Cook's distance<br>X: %{x}<br>Cook's distance: %{y}<extra></extra>"),
        ),
        row=3,
        col=1,
    )
    threshold_color = "#b23a48"
    x_min = min(observed_x)
    x_max = max(observed_x)
    shapes, annotations = residual_threshold_shapes(
        x_min,
        x_max,
        "x2",
        "y2",
        threshold=standardized_threshold,
    )
    shapes.append(
        {
            "type": "line",
            "xref": "x3",
            "yref": "y3",
            "x0": x_min,
            "x1": x_max,
            "y0": cooks_threshold,
            "y1": cooks_threshold,
            "line": {"color": threshold_color, "width": 1.0, "dash": "dash"},
        }
    )
    annotations.append(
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
        }
    )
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
    layout["annotations"] = annotations
    graph_notes = [f"Influence diagnostics: {influence.note}"] if influence.note else []
    graph_notes.extend(refit_notes)
    return BuiltXyFigure(
        figure=serialize_figure(figure, layout),
        series=[series_result(scene, available=True, notes=notes)],
        notes=graph_notes,
    )


def _build_nonlinear_figure(scene: XySeriesScene, params: XyGraphParams) -> BuiltXyFigure:
    style = params.style
    notes = row_notes(scene)
    equation = params.equation
    assert equation is not None
    points = scene.points
    if not points:
        return unavailable_figure([scene], params, "No numeric X-Y pairs")
    fit = fit_nonlinear(
        np.asarray([point[0] for point in points], dtype=float),
        np.asarray([point[1] for point in points], dtype=float),
        equation,
        params.confidence_level,
        params.initial_values,
        params.fixed_values,
        params.bounds,
        params.interpolation_y,
        params.weight_by,
        custom_equation=params.custom_equation,
    )
    if not fit.available:
        return unavailable_figure([scene], params, fit.note or "Curve fit is not available.")
    if fit.weighted_out_pairs > 0:
        notes.append(weighted_out_note(fit.weighted_out_pairs))
    if fit.domain_out_pairs > 0:
        notes.append(domain_out_note(fit.domain_out_pairs, equation))

    figure = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.1,
        row_heights=[0.68, 0.32],
    )
    grid_x = [point[0] for point in fit.curve]
    curve_y = [point[1] for point in fit.curve]
    if fit.prediction_band:
        add_band(
            figure,
            [point.x for point in fit.prediction_band],
            [point.lower for point in fit.prediction_band],
            [point.upper for point in fit.prediction_band],
            name=f"{band_label(params.confidence_level)} prediction band",
            color=style.color,
            alpha=0.12,
        )
    if fit.confidence_band:
        add_band(
            figure,
            [point.x for point in fit.confidence_band],
            [point.lower for point in fit.confidence_band],
            [point.upper for point in fit.confidence_band],
            name=f"{band_label(params.confidence_level)} confidence band",
            color=style.color,
            alpha=0.28,
        )
    figure.add_trace(
        curve_trace(
            grid_x,
            curve_y,
            name=f"Fitted {fit.equation_label}",
            style=style,
        ),
        row=1,
        col=1,
    )
    figure.add_trace(point_trace(scene, style=style), row=1, col=1)
    for trace in interpolation_traces(
        fit.interpolations,
        style=style,
        name_prefix="Interpolated Y = ",
    ):
        figure.add_trace(trace, row=1, col=1)
    residual_x = [point.x for point in fit.residual_points]
    residual_y = [point.standardized_residual for point in fit.residual_points]
    figure.add_trace(
        residual_trace(
            residual_x,
            residual_y,
            name="Standardized residuals",
            style=style,
        ),
        row=2,
        col=1,
    )
    x_min = min(residual_x)
    x_max = max(residual_x)
    shapes, annotations = residual_threshold_shapes(x_min, x_max, "x2", "y2")
    layout = style_layout(style, showlegend=True, shapes=shapes)
    layout["margin"] = {
        "l": 70,
        "r": 30,
        "t": 80 if style.title else 60,
        "b": 75,
    }
    layout["xaxis2"] = {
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
    layout["annotations"] = annotations
    graph_notes = [f"Curve fit: {fit.note}"] if fit.note else []
    return BuiltXyFigure(
        figure=serialize_figure(figure, layout),
        series=[series_result(scene, available=True, notes=notes)],
        notes=graph_notes,
    )


def build_xy_figure(
    scenes: list[XySeriesScene], params: XyGraphParams, x_title: str
) -> BuiltXyFigure:
    """Build a scatter, line, regression, or nonlinear figure from XY scenes."""
    if params.graph_type == "regression":
        return _build_regression_figure(scenes[0], params)
    if params.graph_type == "nonlinear":
        if params.shared_parameters:
            return build_nonlinear_global_figure(scenes, params, x_title)
        return _build_nonlinear_figure(scenes[0], params)
    style = params.style
    show_legend = len(scenes) > 1
    figure = go.Figure()
    results: list[GraphSeriesResult] = []

    for series_index, scene in enumerate(scenes):
        notes = row_notes(scene)
        points = scene.points
        if not points:
            results.append(
                series_result(
                    scene,
                    available=False,
                    note="No numeric X-Y pairs",
                    notes=notes,
                )
            )
            continue

        resolved = resolve_series_style(style, series_index)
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
                "color": resolved.color,
                "size": style.point_size,
                "symbol": resolved.point_shape,
            },
            "showlegend": show_legend,
            "hovertemplate": (
                f"{escape_text(scene.title)}<br>X: %{{x}}<br>Y: %{{y}}<extra></extra>"
            ),
        }
        if params.graph_type == "line":
            trace_args["line"] = {
                "color": resolved.color,
                "width": style.line_width,
            }
        figure.add_trace(go.Scatter(**trace_args))
        results.append(series_result(scene, available=True, notes=notes))

    payload = serialize_figure(figure, continuous_layout(style, showlegend=show_legend))
    source_notes = (
        []
        if any(series.available for series in results)
        else ["No series could be plotted for this graph."]
    )
    return BuiltXyFigure(figure=payload, series=results, notes=source_notes)
