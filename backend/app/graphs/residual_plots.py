"""Standardized residual plots for fits and model comparisons."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

import plotly.graph_objects as go
from plotly.subplots import make_subplots
from scipy.stats import norm

from app.graphs.common import escape_text, serialize_figure, style_layout
from app.graphs.models import FigurePayload, GraphStyle
from app.graphs.nonlinear_fit_plots import MODEL_A_COLOR, MODEL_B_COLOR, OBSERVED_POINT_SIZE
from app.stats.common import ResidualPoint
from app.stats.multiple_linear_regression_models import MultipleLinearRegressionResult
from app.stats.nonlinear_model_comparison_global_models import (
    GlobalNonlinearModelComparisonResult,
)
from app.stats.nonlinear_model_comparison_models import (
    NonlinearModelComparisonResult,
)
from app.stats.nonlinear_regression_models import NonlinearRegressionResult
from app.stats.simple_linear_regression_models import SimpleLinearRegressionResult

ZERO_LINE_COLOR = "#666666"
Y_TITLE = "Standardized residual"
FITTED_X_TITLE = "Fitted value"
ORDER_LABEL = "Observation order"
QQ_LABEL = "Theoretical normal quantile"
ORDER_X_TITLE = "Observation<br>order"
QQ_X_TITLE = "Theoretical<br>normal quantile"
PANEL_LABELS = (
    "residual vs X",
    "residual vs fitted",
    "residual vs order",
    "normal Q-Q",
)


@dataclass(frozen=True)
class _PlotPoint:
    x: float
    fitted: float
    standardized_residual: float
    order: int


@dataclass(frozen=True)
class _Series:
    name: str
    points: Sequence[_PlotPoint]
    color: str


@dataclass(frozen=True)
class _Panel:
    title: str
    series: Sequence[_Series]


def _axis_key(prefix: str, index: int) -> str:
    return prefix if index == 1 else f"{prefix}{index}"


class _ResidualFields(Protocol):
    fitted: float
    standardized_residual: float | None


def _series_values(
    name: str,
    points: Sequence[_ResidualFields],
    x_values: Sequence[float],
    color: str,
) -> list[_Series]:
    plotted: list[_PlotPoint] = []
    for order, (x_value, point) in enumerate(zip(x_values, points, strict=True), start=1):
        value = point.standardized_residual
        if value is not None:
            plotted.append(_PlotPoint(x_value, point.fitted, value, order))
    if not plotted:
        return []
    return [_Series(name=name, points=plotted, color=color)]


def _series(name: str, points: Sequence[ResidualPoint], color: str) -> list[_Series]:
    return _series_values(name, points, [point.x for point in points], color)


def normal_qq_points(values: Sequence[float]) -> list[tuple[float, float]]:
    """Return R qqnorm-style theoretical quantiles and sorted values."""
    ordered = sorted(values)
    count = len(ordered)
    if count == 0:
        return []
    a = 3.0 / 8.0 if count <= 10 else 0.5
    denominator = count + 1.0 - 2.0 * a
    return [
        (float(norm.ppf((index - a) / denominator)), value)
        for index, value in enumerate(ordered, start=1)
    ]


def _add_trace(
    figure: go.Figure,
    series: _Series,
    x_values: Sequence[float | int],
    y_values: Sequence[float],
    x_label: str,
    *,
    row: int,
    col: int,
    panel_label: str,
    legend_names: set[str],
) -> None:
    figure.add_trace(
        go.Scatter(
            x=x_values,
            y=y_values,
            mode="markers",
            name=series.name,
            showlegend=series.name not in legend_names,
            marker={
                "color": series.color,
                "size": OBSERVED_POINT_SIZE,
                "symbol": "circle",
            },
            hovertemplate=(
                f"{panel_label}<br>{x_label}: %{{x}}<br>{Y_TITLE}: %{{y}}<extra></extra>"
            ),
        ),
        row=row,
        col=col,
    )
    legend_names.add(series.name)


def _build_figure(
    title: str,
    x_title: str,
    panels: Sequence[_Panel],
    *,
    first_panel_label: str = PANEL_LABELS[0],
) -> FigurePayload | None:
    visible_panels = [panel for panel in panels if panel.series]
    if not visible_panels:
        return None
    block_count = len(visible_panels)
    panel_labels = [escape_text(panel.title) for panel in visible_panels]
    panel_suffixes = (first_panel_label, *PANEL_LABELS[1:])
    subplot_titles = [f"{label}<br>{suffix}" for label in panel_labels for suffix in panel_suffixes]
    figure = make_subplots(
        rows=2 * block_count,
        cols=2,
        subplot_titles=subplot_titles,
        horizontal_spacing=0.1,
        vertical_spacing=0.13,
    )
    figure.update_annotations(font={"size": 11})
    legend_names: set[str] = set()

    for panel_index, panel in enumerate(visible_panels):
        panel_label = panel_labels[panel_index]
        top_row = panel_index * 2 + 1
        bottom_row = top_row + 1
        series_data = [
            (
                series,
                [point.standardized_residual for point in series.points],
                normal_qq_points([point.standardized_residual for point in series.points]),
            )
            for series in panel.series
        ]

        for series, y_values, _ in series_data:
            _add_trace(
                figure,
                series,
                [point.x for point in series.points],
                y_values,
                escape_text(x_title),
                row=top_row,
                col=1,
                panel_label=panel_label,
                legend_names=legend_names,
            )
        for series, y_values, _ in series_data:
            _add_trace(
                figure,
                series,
                [point.fitted for point in series.points],
                y_values,
                FITTED_X_TITLE,
                row=top_row,
                col=2,
                panel_label=panel_label,
                legend_names=legend_names,
            )
        for series, y_values, _ in series_data:
            _add_trace(
                figure,
                series,
                [point.order for point in series.points],
                y_values,
                ORDER_LABEL,
                row=bottom_row,
                col=1,
                panel_label=panel_label,
                legend_names=legend_names,
            )
        for series, _, qq_points in series_data:
            _add_trace(
                figure,
                series,
                [theoretical for theoretical, _ in qq_points],
                [value for _, value in qq_points],
                QQ_LABEL,
                row=bottom_row,
                col=2,
                panel_label=panel_label,
                legend_names=legend_names,
            )
        for col in (1, 2):
            figure.add_hline(
                y=0.0, row=top_row, col=col, line_dash="dash", line_color=ZERO_LINE_COLOR
            )
        figure.add_hline(y=0.0, row=bottom_row, col=1, line_dash="dash", line_color=ZERO_LINE_COLOR)
        qq_values = [
            coordinate
            for _, _, qq_points in series_data
            for pair in qq_points
            for coordinate in pair
        ]
        lower = min(qq_values)
        upper = max(qq_values)
        if lower == upper:
            lower -= 1.0
            upper += 1.0
        figure.add_shape(
            type="line",
            x0=lower,
            y0=lower,
            x1=upper,
            y1=upper,
            line={"color": ZERO_LINE_COLOR, "dash": "dash", "width": 1},
            row=bottom_row,
            col=2,
        )

    layout = style_layout(
        GraphStyle(),
        showlegend=True,
        margin={"l": 70, "r": 30, "t": 80, "b": 105},
    )
    layout["title"] = {"text": escape_text(title), "x": 0.5}
    layout["height"] = max(560, 560 * block_count)
    layout["legend"] = {
        "orientation": "h",
        "x": 0.5,
        "xanchor": "center",
        "y": 0.01,
        "yanchor": "bottom",
        "xref": "container",
        "yref": "container",
        "font": {"size": 10},
    }
    x_titles = (escape_text(x_title), FITTED_X_TITLE, ORDER_X_TITLE, QQ_X_TITLE)
    for block_index in range(block_count):
        first_axis = block_index * 4 + 1
        for offset in range(4):
            axis = first_axis + offset
            x_key = _axis_key("xaxis", axis)
            y_key = _axis_key("yaxis", axis)
            layout[x_key] = {
                "automargin": True,
                "title": {"text": x_titles[offset]},
            }
            if offset % 2 == 0:
                layout[y_key] = {"automargin": True, "title": {"text": Y_TITLE}}
            else:
                left_axis = axis - 1
                layout[y_key] = {
                    "automargin": True,
                    "showticklabels": False,
                    "matches": "y" if left_axis == 1 else f"y{left_axis}",
                }
    return serialize_figure(figure, layout)


def build_fit_residual_plot(result: NonlinearRegressionResult) -> FigurePayload | None:
    """Plot standardized residual diagnostics for each Y column."""
    if result.global_fit is not None:
        title = f"Residuals: {result.global_fit.equation_label}"
        entries = [(yr.title, yr.residual_points) for yr in result.global_y_results]
    else:
        label = result.y_results[0].fit.equation_label if result.y_results else ""
        title = f"Residuals: {label}"
        entries = [(yr.title, yr.fit.residual_points) for yr in result.y_results]
    panels = [
        _Panel(title=panel_title, series=_series("Residuals", points, MODEL_A_COLOR))
        for panel_title, points in entries
    ]
    return _build_figure(title, result.x_column_title, panels)


def build_comparison_residual_plot(
    result: NonlinearModelComparisonResult,
) -> FigurePayload | None:
    """Plot standardized residual diagnostics of both models per Y column."""
    panels = [
        _Panel(
            title=yr.title,
            series=_series(
                f"Model A: {yr.model_a.equation_label}",
                yr.model_a.residual_points,
                MODEL_A_COLOR,
            )
            + _series(
                f"Model B: {yr.model_b.equation_label}",
                yr.model_b.residual_points,
                MODEL_B_COLOR,
            ),
        )
        for yr in result.y_results
    ]
    return _build_figure("Nonlinear model comparison residuals", result.x_column_title, panels)


def build_global_comparison_residual_plot(
    result: GlobalNonlinearModelComparisonResult,
) -> FigurePayload | None:
    """Plot global comparison standardized residual diagnostics per Y column."""
    model_b_results = {yr.column_index: yr for yr in result.model_b.y_results}
    model_a_columns = {yr.column_index for yr in result.model_a.y_results}
    panels = [
        _Panel(
            title=yr_a.title,
            series=_series(
                f"Model A: {result.model_a.equation_label}",
                yr_a.residual_points,
                MODEL_A_COLOR,
            )
            + _series(
                f"Model B: {result.model_b.equation_label}",
                (
                    model_b_results[yr_a.column_index].residual_points
                    if yr_a.column_index in model_b_results
                    else []
                ),
                MODEL_B_COLOR,
            ),
        )
        for yr_a in result.model_a.y_results
    ]
    panels.extend(
        _Panel(
            title=yr_b.title,
            series=_series(
                f"Model B: {result.model_b.equation_label}",
                yr_b.residual_points,
                MODEL_B_COLOR,
            ),
        )
        for yr_b in result.model_b.y_results
        if yr_b.column_index not in model_a_columns
    )
    return _build_figure(
        "Global nonlinear model comparison residuals", result.x_column_title, panels
    )


def build_simple_linear_residual_plot(
    result: SimpleLinearRegressionResult,
) -> FigurePayload | None:
    """Plot simple linear regression standardized residual diagnostics per Y column."""
    panels = [
        _Panel(
            title=yr.title,
            series=_series("Residuals", yr.residual_points, MODEL_A_COLOR),
        )
        for yr in result.y_results
    ]
    return _build_figure("Residuals: simple linear regression", result.x_column_title, panels)


def build_multiple_linear_residual_plot(
    result: MultipleLinearRegressionResult,
) -> FigurePayload | None:
    """Plot multiple linear regression standardized residual diagnostics per Y column."""
    panels = [
        _Panel(
            title=yr.title,
            series=_series_values(
                "Residuals",
                yr.residual_points,
                [point.leverage for point in yr.residual_points],
                MODEL_A_COLOR,
            ),
        )
        for yr in result.y_results
    ]
    return _build_figure(
        "Residuals: multiple linear regression",
        "Leverage",
        panels,
        first_panel_label="residual vs leverage",
    )


__all__ = [
    "build_comparison_residual_plot",
    "build_fit_residual_plot",
    "build_global_comparison_residual_plot",
    "build_multiple_linear_residual_plot",
    "build_simple_linear_residual_plot",
    "normal_qq_points",
]
