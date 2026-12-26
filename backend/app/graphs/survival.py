"""Plotly figure builder for Kaplan-Meier survival curves with censor marks."""

from __future__ import annotations

import plotly.graph_objects as go

from app.graphs.common import continuous_layout, escape_text, serialize_figure
from app.graphs.survival_models import (
    MAX_SURVIVAL_SERIES_COLORS,
    SurvivalGraphGroupResult,
    SurvivalGraphParams,
    SurvivalGraphResult,
)
from app.stats.survival_models import KaplanMeierPoint, SurvivalResult

__all__ = ["compute_survival_graph"]


def _step_coordinates(points: list[KaplanMeierPoint]) -> tuple[list[float], list[float]]:
    xs: list[float] = []
    ys: list[float] = []
    previous_survival = 1.0
    for point in points:
        xs.extend([point.time, point.time])
        ys.extend([previous_survival, point.survival])
        previous_survival = point.survival
    return xs, ys


def _censor_coordinates(
    points: list[KaplanMeierPoint], tick_size: float
) -> tuple[list[float | None], list[float | None]]:
    xs: list[float | None] = []
    ys: list[float | None] = []
    for point in points:
        if point.censored == 0:
            continue
        if xs:
            xs.append(None)
            ys.append(None)
        lower = max(0.0, point.survival - tick_size)
        upper = min(1.0, point.survival + tick_size)
        xs.extend([point.time, point.time])
        ys.extend([lower, upper])
    return xs, ys


def compute_survival_graph(
    analysis: SurvivalResult, params: SurvivalGraphParams
) -> SurvivalGraphResult:
    """Build step curves and censor tick marks from validated survival results."""
    style = params.style
    notes = list(analysis.notes)
    if not analysis.curves:
        notes.append("The table has no rows to plot.")
    if len(analysis.curves) > MAX_SURVIVAL_SERIES_COLORS:
        if style.series_colors:
            notes.append(
                f"This table has {len(analysis.curves)} groups. The graph shows all of them, "
                f"but the color list covers only the first {MAX_SURVIVAL_SERIES_COLORS} groups, "
                "so later groups repeat colors."
            )
        else:
            notes.append(
                f"This table has {len(analysis.curves)} groups. The graph shows all of them "
                "in one line color. Only the first "
                f"{MAX_SURVIVAL_SERIES_COLORS} groups can have their own color."
            )

    colors = style.series_colors or [style.color]
    figure = go.Figure()
    groups: list[SurvivalGraphGroupResult] = []
    for index, curve in enumerate(analysis.curves):
        color = colors[index % len(colors)]
        xs, ys = _step_coordinates(curve.points)
        figure.add_trace(
            go.Scatter(
                x=xs,
                y=ys,
                mode="lines",
                name=escape_text(curve.group),
                showlegend=True,
                line={"color": color, "width": style.line_width},
                hovertemplate="Time %{x}<br>Survival %{y:.4f}<extra></extra>",
            )
        )
        groups.append(
            SurvivalGraphGroupResult(
                group=curve.group,
                subjects=curve.subjects,
                events=curve.events,
                censored=curve.censored,
            )
        )
    for index, curve in enumerate(analysis.curves):
        if not any(point.censored > 0 for point in curve.points):
            continue
        color = colors[index % len(colors)]
        censor_x, censor_y = _censor_coordinates(curve.points, style.censor_tick_size)
        figure.add_trace(
            go.Scatter(
                x=censor_x,
                y=censor_y,
                mode="lines",
                name=f"{escape_text(curve.group)} censored",
                showlegend=False,
                hoverinfo="skip",
                line={"color": color, "width": style.line_width},
            )
        )

    layout = continuous_layout(style, showlegend=bool(analysis.curves))
    layout["xaxis"]["rangemode"] = "tozero"
    layout["yaxis"]["range"] = [0.0, 1.02]
    payload = serialize_figure(figure, layout)
    return SurvivalGraphResult(
        table_id=analysis.table_id,
        table_name=analysis.table_name,
        kind=analysis.kind,
        params=params,
        figure=payload,
        groups=groups,
        notes=notes,
    )
