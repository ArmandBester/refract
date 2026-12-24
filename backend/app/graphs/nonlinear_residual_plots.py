"""Residual plots for nonlinear fits and model comparisons."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import plotly.graph_objects as go
from plotly.subplots import make_subplots

from app.graphs.common import escape_text, serialize_figure, style_layout
from app.graphs.models import FigurePayload, GraphStyle
from app.graphs.nonlinear_fit_plots import MODEL_A_COLOR, MODEL_B_COLOR, OBSERVED_POINT_SIZE
from app.stats.nonlinear_model_comparison_global_models import (
    GlobalNonlinearModelComparisonResult,
)
from app.stats.nonlinear_model_comparison_models import (
    NonlinearModelComparisonResult,
)
from app.stats.nonlinear_regression_models import (
    NonlinearRegressionResult,
    NonlinearResidualPoint,
)

RESIDUAL_COLOR = MODEL_A_COLOR
ZERO_LINE_COLOR = "#666666"
Y_TITLE = "Standardized residual"
FITTED_X_TITLE = "Fitted value"


@dataclass(frozen=True)
class _Series:
    name: str
    points: Sequence[NonlinearResidualPoint]
    color: str


@dataclass(frozen=True)
class _Panel:
    title: str
    series: Sequence[_Series]


def _axis_key(prefix: str, index: int) -> str:
    return prefix if index == 1 else f"{prefix}{index}"


def _build_figure(
    title: str,
    x_title: str,
    panels: Sequence[_Panel],
) -> FigurePayload | None:
    visible_panels = [panel for panel in panels if any(series.points for series in panel.series)]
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

    def show_legend(name: str) -> bool:
        if name in legend_names:
            return False
        legend_names.add(name)
        return True

    for panel_index, panel in enumerate(visible_panels):
        row = panel_index + 1
        panel_label = escape_text(panel.title)
        series_list = [series for series in panel.series if series.points]
        panel = _Panel(title=panel.title, series=series_list)
        for series in series_list:
            figure.add_trace(
                go.Scatter(
                    x=[point.x for point in series.points],
                    y=[point.standardized_residual for point in series.points],
                    mode="markers",
                    name=series.name,
                    showlegend=show_legend(series.name),
                    marker={
                        "color": series.color,
                        "size": OBSERVED_POINT_SIZE,
                        "symbol": "circle",
                    },
                    hovertemplate=(
                        f"{panel_label}<br>X: %{{x}}<br>{Y_TITLE}: %{{y}}<extra></extra>"
                    ),
                ),
                row=row,
                col=1,
            )
        for series in panel.series:
            figure.add_trace(
                go.Scatter(
                    x=[point.fitted for point in series.points],
                    y=[point.standardized_residual for point in series.points],
                    mode="markers",
                    name=series.name,
                    showlegend=show_legend(series.name),
                    marker={
                        "color": series.color,
                        "size": OBSERVED_POINT_SIZE,
                        "symbol": "circle",
                    },
                    hovertemplate=(
                        f"{panel_label}<br>{FITTED_X_TITLE}: %{{x}}<br>"
                        f"{Y_TITLE}: %{{y}}<extra></extra>"
                    ),
                ),
                row=row,
                col=2,
            )
        figure.add_hline(y=0.0, row=row, col=1, line_dash="dash", line_color=ZERO_LINE_COLOR)
        figure.add_hline(y=0.0, row=row, col=2, line_dash="dash", line_color=ZERO_LINE_COLOR)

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
        left_index = (row - 1) * 2 + 1
        right_index = left_index + 1
        left_x = _axis_key("xaxis", left_index)
        right_x = _axis_key("xaxis", right_index)
        left_y = _axis_key("yaxis", left_index)
        right_y = _axis_key("yaxis", right_index)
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
    panels: list[_Panel] = []
    if result.global_fit is not None:
        label = result.global_fit.equation_label
        for global_y in result.global_y_results:
            panels.append(
                _Panel(
                    title=global_y.title,
                    series=[
                        _Series(
                            name="Residuals",
                            points=global_y.residual_points,
                            color=RESIDUAL_COLOR,
                        )
                    ],
                )
            )
    else:
        label = result.y_results[0].fit.equation_label if result.y_results else ""
        for fit_y in result.y_results:
            panels.append(
                _Panel(
                    title=fit_y.title,
                    series=[
                        _Series(
                            name="Residuals",
                            points=fit_y.fit.residual_points,
                            color=RESIDUAL_COLOR,
                        )
                    ],
                )
            )
    return _build_figure(f"Residuals: {label}", result.x_column_title, panels)


def build_comparison_residual_plot(
    result: NonlinearModelComparisonResult,
) -> FigurePayload | None:
    """Plot standardized residuals of both models against X and fitted values."""
    panels: list[_Panel] = []
    for yr in result.y_results:
        series: list[_Series] = []
        if yr.model_a.residual_points:
            series.append(
                _Series(
                    name=f"Model A: {yr.model_a.equation_label}",
                    points=yr.model_a.residual_points,
                    color=MODEL_A_COLOR,
                )
            )
        if yr.model_b.residual_points:
            series.append(
                _Series(
                    name=f"Model B: {yr.model_b.equation_label}",
                    points=yr.model_b.residual_points,
                    color=MODEL_B_COLOR,
                )
            )
        panels.append(_Panel(title=yr.title, series=series))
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
    panels: list[_Panel] = []
    seen: set[int] = set()
    for yr_a in result.model_a.y_results:
        seen.add(yr_a.column_index)
        yr_b = model_b_results.get(yr_a.column_index)
        series: list[_Series] = []
        if yr_a.residual_points:
            series.append(
                _Series(
                    name=f"Model A: {result.model_a.equation_label}",
                    points=yr_a.residual_points,
                    color=MODEL_A_COLOR,
                )
            )
        if yr_b is not None and yr_b.residual_points:
            series.append(
                _Series(
                    name=f"Model B: {result.model_b.equation_label}",
                    points=yr_b.residual_points,
                    color=MODEL_B_COLOR,
                )
            )
        panels.append(_Panel(title=yr_a.title, series=series))
    for yr_b in result.model_b.y_results:
        if yr_b.column_index in seen:
            continue
        series = []
        if yr_b.residual_points:
            series.append(
                _Series(
                    name=f"Model B: {result.model_b.equation_label}",
                    points=yr_b.residual_points,
                    color=MODEL_B_COLOR,
                )
            )
        panels.append(_Panel(title=yr_b.title, series=series))
    return _build_figure(
        "Global nonlinear model comparison residuals",
        result.x_column_title,
        panels,
    )


__all__ = [
    "build_comparison_residual_plot",
    "build_fit_residual_plot",
    "build_global_comparison_residual_plot",
]
