"""Diagnostic figures for the nested mixed model."""

from __future__ import annotations

from typing import Any

import numpy as np
import plotly.graph_objects as go

from app.graphs.common import serialize_figure
from app.graphs.models import FigurePayload
from app.graphs.residual_plots import normal_qq_points


def build_nested_qq_figure(residuals: list[Any]) -> FigurePayload | None:
    """Plot a normal Q-Q plot of the conditional residuals."""
    values = [item.residual for item in residuals if item.residual is not None]
    if len(values) < 2:
        return None
    points = normal_qq_points(values)
    if not points:
        return None
    figure = go.Figure()
    figure.add_trace(
        go.Scatter(
            x=[theoretical for theoretical, _ in points],
            y=[value for _, value in points],
            mode="markers",
            name="Residuals",
        )
    )
    mean = float(np.mean(values))
    sd = float(np.std(values, ddof=1)) if len(values) >= 2 else 0.0
    if sd <= 0:
        sd = 1.0
    xs = [points[0][0], points[-1][0]]
    figure.add_trace(
        go.Scatter(
            x=xs,
            y=[mean + sd * x for x in xs],
            mode="lines",
            name="Normal reference",
            line={"dash": "dash", "color": "#666666"},
        )
    )
    layout: dict[str, Any] = {
        "title": {"text": "Nested mixed-model Q-Q plot"},
        "xaxis": {"title": {"text": "Theoretical normal quantile"}},
        "yaxis": {"title": {"text": "Conditional residual"}},
        "showlegend": True,
    }
    return serialize_figure(figure, layout)


__all__ = ["build_nested_qq_figure"]