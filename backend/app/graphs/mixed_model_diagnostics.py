"""Residual plot for the random-intercept mixed model."""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go

from app.graphs.common import serialize_figure
from app.graphs.models import FigurePayload
from app.stats.repeated_measures_mixed_model_models import RepeatedMeasuresMixedModelResidual


def build_residual_figure(residuals: list[RepeatedMeasuresMixedModelResidual]) -> FigurePayload:
    """Plot residuals against fitted values, grouped by condition."""
    figure = go.Figure()
    conditions = sorted({item.condition for item in residuals})
    for condition in conditions:
        points = [item for item in residuals if item.condition == condition]
        fitted = [item.fitted for item in points if item.fitted is not None]
        residual = [item.residual for item in points if item.residual is not None]
        figure.add_trace(
            go.Scatter(
                x=fitted,
                y=residual,
                mode="markers",
                name=condition,
            )
        )
    figure.add_hline(y=0.0, line_dash="dash", line_color="#666666")
    layout: dict[str, Any] = {
        "title": {"text": "Mixed-model residuals"},
        "xaxis": {"title": {"text": "Fitted value"}},
        "yaxis": {"title": {"text": "Residual"}},
        "showlegend": True,
    }
    return serialize_figure(figure, layout)
