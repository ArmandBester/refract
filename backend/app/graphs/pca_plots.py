"""Scree, loading, and biplot figures for principal component analysis."""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go

from app.graphs.common import escape_text, serialize_figure
from app.graphs.models import FigurePayload
from app.stats.pca_models import PcaResult

OBSERVED_COLOR = "#2f6f9f"
PARALLEL_COLOR = "#c0504d"
KAISER_COLOR = "#666666"
SCORE_COLOR = "#2f6f9f"
LOADING_COLOR = "#c0504d"
ZERO_LINE_COLOR = "#999999"


def _base_layout(
    title: str,
    x_title: str,
    y_title: str,
    *,
    height: int,
    showlegend: bool,
) -> dict[str, Any]:
    return {
        "title": {"text": title, "x": 0.5, "xanchor": "center"},
        "xaxis": {"title": {"text": x_title}, "automargin": True},
        "yaxis": {"title": {"text": y_title}, "automargin": True},
        "showlegend": showlegend,
        "margin": {"l": 70, "r": 30, "t": 60, "b": 60},
        "height": height,
    }


def build_pca_scree_plot(result: PcaResult) -> FigurePayload | None:
    """Plot observed eigenvalues, parallel-analysis thresholds, and the Kaiser line."""
    if not result.available or not result.eigenvalues:
        return None
    components = [entry.component for entry in result.eigenvalues]
    eigenvalues = [entry.eigenvalue for entry in result.eigenvalues]
    figure = go.Figure()
    figure.add_trace(
        go.Scatter(
            x=components,
            y=eigenvalues,
            mode="lines+markers",
            name="Observed eigenvalues",
            line={"color": OBSERVED_COLOR, "width": 2},
            marker={"color": OBSERVED_COLOR, "size": 7},
            hovertemplate="Component %{x}<br>Eigenvalue %{y:.4g}<extra></extra>",
        )
    )
    if result.parallel_analysis.available and result.parallel_analysis.thresholds:
        thresholds = result.parallel_analysis.thresholds
        figure.add_trace(
            go.Scatter(
                x=components[: len(thresholds)],
                y=thresholds,
                mode="lines+markers",
                name="Parallel analysis threshold",
                line={"color": PARALLEL_COLOR, "width": 2, "dash": "dash"},
                marker={"color": PARALLEL_COLOR, "size": 6, "symbol": "diamond"},
                hovertemplate="Component %{x}<br>Threshold %{y:.4g}<extra></extra>",
            )
        )
    figure.add_trace(
        go.Scatter(
            x=[0.5, len(components) + 0.5],
            y=[result.kaiser.threshold, result.kaiser.threshold],
            mode="lines",
            name=f"Kaiser threshold ({result.kaiser.threshold:g})",
            line={"color": KAISER_COLOR, "width": 1, "dash": "dot"},
            hoverinfo="skip",
        )
    )
    layout = _base_layout(
        "Scree plot",
        "Component",
        "Eigenvalue",
        height=420,
        showlegend=True,
    )
    layout["xaxis"]["dtick"] = 1
    layout["yaxis"]["rangemode"] = "tozero"
    return serialize_figure(figure, layout)


def build_pca_loadings_plot(result: PcaResult) -> FigurePayload | None:
    """Plot reported variable loadings as a variable-by-component heatmap."""
    if not result.available or not result.loadings or not result.variables:
        return None
    components = [f"PC{component.component}" for component in result.loadings]
    titles = [escape_text(variable.column) for variable in result.variables]
    values = [
        [component.loadings[variable_index].loading for component in result.loadings]
        for variable_index in range(len(result.variables))
    ]
    figure = go.Figure(
        data=[
            go.Heatmap(
                x=components,
                y=titles,
                z=values,
                zmid=0.0,
                colorscale="RdBu",
                reversescale=True,
                colorbar={"title": {"text": "Loading"}},
                hovertemplate="%{y}<br>%{x}<br>Loading %{z:.4f}<extra></extra>",
            )
        ]
    )
    height = max(320, min(800, 26 * len(titles) + 120))
    layout = _base_layout(
        "Loadings plot",
        "Component",
        "Variable",
        height=height,
        showlegend=False,
    )
    layout["yaxis"]["autorange"] = "reversed"
    layout["margin"]["l"] = 120
    return serialize_figure(figure, layout)


def build_pca_biplot(result: PcaResult) -> FigurePayload | None:
    """Plot raw scores and unit-length loading arrows for PC1 and PC2."""
    if not result.available or result.reported_components < 2 or len(result.loadings) < 2:
        return None
    if not result.scores or len(result.eigenvalues) < 2:
        return None
    first_loadings = result.loadings[0].loadings
    second_loadings = result.loadings[1].loadings
    score_x = [score.scores[0] for score in result.scores]
    score_y = [score.scores[1] for score in result.scores]
    row_numbers = [score.row_index + 1 for score in result.scores]
    figure = go.Figure()
    figure.add_trace(
        go.Scatter(
            x=score_x,
            y=score_y,
            mode="markers",
            name="Scores",
            customdata=row_numbers,
            marker={"color": SCORE_COLOR, "size": 7, "opacity": 0.75},
            hovertemplate=("Row %{customdata}<br>PC1: %{x:.4g}<br>PC2: %{y:.4g}<extra></extra>"),
        )
    )
    annotations: list[dict[str, Any]] = []
    for first, second in zip(first_loadings, second_loadings, strict=True):
        x_value = first.loading
        y_value = second.loading
        annotations.append(
            {
                "x": x_value,
                "y": y_value,
                "ax": 0,
                "ay": 0,
                "xref": "x",
                "yref": "y",
                "axref": "x",
                "ayref": "y",
                "text": "",
                "showarrow": True,
                "arrowhead": 2,
                "arrowsize": 1,
                "arrowwidth": 1,
                "arrowcolor": LOADING_COLOR,
            }
        )
        annotations.append(
            {
                "x": x_value,
                "y": y_value,
                "xref": "x",
                "yref": "y",
                "text": escape_text(first.column),
                "showarrow": False,
                "font": {"size": 10, "color": LOADING_COLOR},
                "xanchor": "left" if x_value >= 0 else "right",
                "yanchor": "bottom" if y_value >= 0 else "top",
                "xshift": 6 if x_value >= 0 else -6,
                "yshift": 6 if y_value >= 0 else -6,
            }
        )
    figure.add_trace(
        go.Scatter(
            x=[None],
            y=[None],
            mode="lines",
            name="Loadings",
            line={"color": LOADING_COLOR, "width": 1},
            hoverinfo="skip",
        )
    )
    x_title = f"PC1 ({result.eigenvalues[0].proportion_of_variance * 100:.1f}% variance)"
    y_title = f"PC2 ({result.eigenvalues[1].proportion_of_variance * 100:.1f}% variance)"
    layout = _base_layout(
        "PCA biplot",
        x_title,
        y_title,
        height=460,
        showlegend=True,
    )
    layout["yaxis"]["scaleanchor"] = "x"
    layout["yaxis"]["scaleratio"] = 1
    layout["annotations"] = annotations
    figure.add_hline(y=0.0, line={"width": 1, "color": ZERO_LINE_COLOR, "dash": "dot"})
    figure.add_vline(x=0.0, line={"width": 1, "color": ZERO_LINE_COLOR, "dash": "dot"})
    return serialize_figure(figure, layout)


__all__ = [
    "build_pca_biplot",
    "build_pca_loadings_plot",
    "build_pca_scree_plot",
]
