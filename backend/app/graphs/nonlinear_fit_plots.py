"""Plotly figures for global nonlinear fits and model comparisons."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import plotly.graph_objects as go
from plotly.subplots import make_subplots

from app.graphs.common import escape_text, rgba, serialize_figure, style_layout
from app.graphs.models import FigurePayload, GraphStyle
from app.stats.nonlinear_model_comparison_global_models import (
    GlobalNonlinearModelComparisonResult,
)
from app.stats.nonlinear_model_comparison_models import (
    NonlinearModelComparisonResult,
)
from app.stats.nonlinear_regression_models import (
    NonlinearCurvePoint,
    NonlinearRegressionResult,
)

MODEL_A_COLOR = "#2f6f9f"
MODEL_B_COLOR = "#b23a48"
OBSERVED_COLOR = "#374151"
OBSERVED_POINT_SIZE = 8.0
CURVE_LINE_WIDTH = 2.2
BAND_ALPHA = 0.22
PREDICTION_BAND_ALPHA = 0.12


@dataclass(frozen=True)
class _Curve:
    name: str
    points: Sequence[NonlinearCurvePoint]
    color: str


@dataclass(frozen=True)
class _Band:
    name: str
    points: Sequence[tuple[float, float, float]]
    color: str
    alpha: float = BAND_ALPHA


@dataclass(frozen=True)
class _Panel:
    title: str
    observations: Sequence[NonlinearCurvePoint]
    curves: Sequence[_Curve]
    bands: Sequence[_Band] = ()


def _build_figure(title: str, x_title: str, panels: Sequence[_Panel]) -> FigurePayload | None:
    visible_panels = [panel for panel in panels if panel.curves]
    if not visible_panels:
        return None
    rows = len(visible_panels)
    figure = make_subplots(
        rows=rows,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.08,
    )
    legend_names: set[str] = set()

    def show_legend(name: str) -> bool:
        if name in legend_names:
            return False
        legend_names.add(name)
        return True

    for panel_index, panel in enumerate(visible_panels):
        row = panel_index + 1
        if panel.observations:
            observation_name = "Observed points"
            figure.add_trace(
                go.Scatter(
                    x=[point.x for point in panel.observations],
                    y=[point.y for point in panel.observations],
                    mode="markers",
                    name=observation_name,
                    showlegend=show_legend(observation_name),
                    marker={
                        "color": OBSERVED_COLOR,
                        "size": OBSERVED_POINT_SIZE,
                        "symbol": "circle",
                    },
                    hovertemplate=(
                        f"{escape_text(panel.title)}<br>X: %{{x}}<br>Y: %{{y}}<extra></extra>"
                    ),
                ),
                row=row,
                col=1,
            )
        for band in panel.bands:
            figure.add_trace(
                go.Scatter(
                    x=[point[0] for point in band.points],
                    y=[point[1] for point in band.points],
                    mode="lines",
                    line={"width": 0},
                    showlegend=False,
                    hoverinfo="skip",
                ),
                row=row,
                col=1,
            )
            figure.add_trace(
                go.Scatter(
                    x=[point[0] for point in band.points],
                    y=[point[2] for point in band.points],
                    mode="lines",
                    line={"width": 0},
                    fill="tonexty",
                    fillcolor=rgba(band.color, band.alpha),
                    name=band.name,
                    showlegend=show_legend(band.name),
                    hoverinfo="skip",
                ),
                row=row,
                col=1,
            )
        for curve in panel.curves:
            figure.add_trace(
                go.Scatter(
                    x=[point.x for point in curve.points],
                    y=[point.y for point in curve.points],
                    mode="lines",
                    name=curve.name,
                    showlegend=show_legend(curve.name),
                    line={"color": curve.color, "width": CURVE_LINE_WIDTH},
                    hovertemplate=(
                        f"{escape_text(curve.name)}<br>X: %{{x}}<br>Y: %{{y}}<extra></extra>"
                    ),
                ),
                row=row,
                col=1,
            )

    layout = style_layout(
        GraphStyle(),
        showlegend=True,
        margin={"l": 70, "r": 30, "t": 80, "b": 75},
    )
    layout["title"] = {"text": escape_text(title), "x": 0.5}
    layout["height"] = max(360, 280 * rows)
    for panel_index, panel in enumerate(visible_panels):
        key = "yaxis" if panel_index == 0 else f"yaxis{panel_index + 1}"
        layout[key] = {
            "automargin": True,
            "title": {"text": escape_text(panel.title)},
        }
    bottom_key = "xaxis" if rows == 1 else f"xaxis{rows}"
    layout[bottom_key] = {
        "automargin": True,
        "title": {"text": escape_text(x_title)},
    }
    return serialize_figure(figure, layout)


def build_global_fit_plot(result: NonlinearRegressionResult) -> FigurePayload | None:
    """Plot observed points, fitted curve, and band for each Y column."""
    fit = result.global_fit
    if fit is None or not fit.available:
        return None
    level = result.params.confidence_level * 100
    panels: list[_Panel] = []
    for yr in result.global_y_results:
        observations = [
            NonlinearCurvePoint(x=point.x, y=point.fitted + point.residual)
            for point in yr.residual_points
        ]
        curves: list[_Curve] = []
        if yr.curve:
            curves.append(
                _Curve(
                    name=f"Fitted curve: {fit.equation_label}",
                    points=yr.curve,
                    color=MODEL_A_COLOR,
                )
            )
        bands: list[_Band] = []
        if yr.prediction_band:
            bands.append(
                _Band(
                    name=f"{level:g}% prediction band",
                    points=[(point.x, point.lower, point.upper) for point in yr.prediction_band],
                    color=MODEL_A_COLOR,
                    alpha=PREDICTION_BAND_ALPHA,
                )
            )
        if yr.confidence_band:
            bands.append(
                _Band(
                    name=f"{level:g}% confidence band",
                    points=[(point.x, point.lower, point.upper) for point in yr.confidence_band],
                    color=MODEL_A_COLOR,
                )
            )
        panels.append(
            _Panel(
                title=yr.title,
                observations=observations,
                curves=curves,
                bands=bands,
            )
        )
    return _build_figure(
        f"Global nonlinear fit: {fit.equation_label}",
        result.x_column_title,
        panels,
    )


def build_model_comparison_plot(
    result: NonlinearModelComparisonResult,
) -> FigurePayload | None:
    """Plot observed points and both fitted model curves for each Y column."""
    panels: list[_Panel] = []
    for yr in result.y_results:
        curves: list[_Curve] = []
        if yr.model_a.available and yr.model_a.curve:
            curves.append(
                _Curve(
                    name=f"Model A: {yr.model_a.equation_label}",
                    points=yr.model_a.curve,
                    color=MODEL_A_COLOR,
                )
            )
        if yr.model_b.available and yr.model_b.curve:
            curves.append(
                _Curve(
                    name=f"Model B: {yr.model_b.equation_label}",
                    points=yr.model_b.curve,
                    color=MODEL_B_COLOR,
                )
            )
        panels.append(_Panel(title=yr.title, observations=yr.observations, curves=curves))
    return _build_figure(
        "Nonlinear model comparison",
        result.x_column_title,
        panels,
    )


def build_global_comparison_plot(
    result: GlobalNonlinearModelComparisonResult,
) -> FigurePayload | None:
    """Plot observed points and both global fitted model curves per Y column."""
    panels: list[_Panel] = []
    observations_by_column = {item.column_index: item.points for item in result.observations}
    model_b_results = {yr.column_index: yr for yr in result.model_b.y_results}
    for yr_a in result.model_a.y_results:
        yr_b = model_b_results.get(yr_a.column_index)
        curves: list[_Curve] = []
        if result.model_a.available and yr_a.curve:
            curves.append(
                _Curve(
                    name=f"Model A: {result.model_a.equation_label}",
                    points=yr_a.curve,
                    color=MODEL_A_COLOR,
                )
            )
        if result.model_b.available and yr_b is not None and yr_b.curve:
            curves.append(
                _Curve(
                    name=f"Model B: {result.model_b.equation_label}",
                    points=yr_b.curve,
                    color=MODEL_B_COLOR,
                )
            )
        panels.append(
            _Panel(
                title=yr_a.title,
                observations=observations_by_column.get(yr_a.column_index, []),
                curves=curves,
            )
        )
    return _build_figure(
        "Global nonlinear model comparison",
        result.x_column_title,
        panels,
    )


__all__ = [
    "build_global_comparison_plot",
    "build_global_fit_plot",
    "build_model_comparison_plot",
]
