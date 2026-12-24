"""Standardized residual plots for fits and model comparisons."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import plotly.graph_objects as go
from plotly.subplots import make_subplots

from app.graphs.common import escape_text, serialize_figure, style_layout
from app.graphs.models import FigurePayload, GraphStyle
from app.graphs.nonlinear_fit_plots import MODEL_A_COLOR, MODEL_B_COLOR, OBSERVED_POINT_SIZE
from app.stats.common import ResidualPoint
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


@dataclass(frozen=True)
class _PlotPoint:
    x: float
    fitted: float
    standardized_residual: float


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


def _series(name: str, points: Sequence[ResidualPoint], color: str) -> list[_Series]:
    plotted: list[_PlotPoint] = []
    for point in points:
        value = point.standardized_residual
        if value is not None:
            plotted.append(_PlotPoint(point.x, point.fitted, value))
    if not plotted:
        return []
    return [_Series(name=name, points=plotted, color=color)]


def _build_figure(
    title: str,
    x_title: str,
    panels: Sequence[_Panel],
) -> FigurePayload | None:
    visible_panels = [panel for panel in panels if panel.series]
    if not visible_panels:
        return None
    rows = len(visible_panels)
    subplot_titles: list[str] = []
    for panel in visible_panels:
        panel_label = escape_text(panel.title)
        subplot_titles.append(f"{panel_label}<br>residual vs X")
        subplot_titles.append(f"{panel_label}<br>residual vs fitted")
    figure = make_subplots(
        rows=rows,
        cols=2,
        subplot_titles=subplot_titles,
        horizontal_spacing=0.1,
        vertical_spacing=0.18 if rows > 1 else 0.0,
    )
    figure.update_annotations(font={"size": 11})
    legend_names: set[str] = set()

    def add_points(
        series: _Series,
        x_values: list[float],
        x_label: str,
        row: int,
        col: int,
        panel_label: str,
    ) -> None:
        show_legend = series.name not in legend_names
        legend_names.add(series.name)
        figure.add_trace(
            go.Scatter(
                x=x_values,
                y=[point.standardized_residual for point in series.points],
                mode="markers",
                name=series.name,
                showlegend=show_legend,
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

    for row, panel in enumerate(visible_panels, start=1):
        panel_label = escape_text(panel.title)
        for series in panel.series:
            add_points(series, [point.x for point in series.points], "X", row, 1, panel_label)
        for series in panel.series:
            add_points(
                series,
                [point.fitted for point in series.points],
                FITTED_X_TITLE,
                row,
                2,
                panel_label,
            )
        for col in (1, 2):
            figure.add_hline(y=0.0, row=row, col=col, line_dash="dash", line_color=ZERO_LINE_COLOR)

    layout = style_layout(
        GraphStyle(),
        showlegend=True,
        margin={"l": 70, "r": 30, "t": 80, "b": 105},
    )
    layout["title"] = {"text": escape_text(title), "x": 0.5}
    layout["height"] = max(400, 330 * rows)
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
    for row in range(1, rows + 1):
        left = (row - 1) * 2 + 1
        right = left + 1
        left_x = _axis_key("xaxis", left)
        right_x = _axis_key("xaxis", right)
        left_y = _axis_key("yaxis", left)
        right_y = _axis_key("yaxis", right)
        layout[left_x] = {"automargin": True}
        layout[right_x] = {"automargin": True}
        layout[left_y] = {"automargin": True, "title": {"text": Y_TITLE}}
        layout[right_y] = {"automargin": True, "showticklabels": False}
        if row == rows:
            layout[left_x]["title"] = {"text": escape_text(x_title)}
            layout[right_x]["title"] = {"text": FITTED_X_TITLE}
    return serialize_figure(figure, layout)


def build_fit_residual_plot(result: NonlinearRegressionResult) -> FigurePayload | None:
    """Plot standardized residuals against X and fitted values for each Y column."""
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
    """Plot standardized residuals of both models against X and fitted values."""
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
    return _build_figure(
        "Nonlinear model comparison residuals",
        result.x_column_title,
        panels,
    )


def build_global_comparison_residual_plot(
    result: GlobalNonlinearModelComparisonResult,
) -> FigurePayload | None:
    """Plot global comparison standardized residuals of both models per Y column."""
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
        "Global nonlinear model comparison residuals",
        result.x_column_title,
        panels,
    )


def build_simple_linear_residual_plot(
    result: SimpleLinearRegressionResult,
) -> FigurePayload | None:
    """Plot simple linear regression standardized residuals per Y column."""
    panels = [
        _Panel(
            title=yr.title,
            series=_series("Residuals", yr.residual_points, MODEL_A_COLOR),
        )
        for yr in result.y_results
    ]
    return _build_figure(
        "Residuals: simple linear regression",
        result.x_column_title,
        panels,
    )


__all__ = [
    "build_comparison_residual_plot",
    "build_fit_residual_plot",
    "build_global_comparison_residual_plot",
    "build_simple_linear_residual_plot",
]
