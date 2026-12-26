"""Plotly figure builder for Kaplan-Meier survival curves with censor marks."""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go

from app.graphs.common import (
    continuous_layout,
    escape_text,
    rgba,
    serialize_figure,
)
from app.graphs.survival_models import (
    MAX_SURVIVAL_SERIES_COLORS,
    SurvivalGraphParams,
    SurvivalGraphResult,
)
from app.stats.survival_models import (
    KaplanMeierCurve,
    KaplanMeierPoint,
    SurvivalResult,
)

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


def _band_coordinates(
    points: list[KaplanMeierPoint], *, upper: bool
) -> tuple[list[float], list[float | None]]:
    xs: list[float] = []
    ys: list[float | None] = []
    previous: float | None = 1.0
    for point in points:
        value = point.ci_upper if upper else point.ci_lower
        if value is None:
            xs.extend([point.time, point.time])
            ys.extend([None, None])
            previous = None
            continue
        if previous is None:
            previous = value
        xs.extend([point.time, point.time])
        ys.extend([previous, value])
        previous = value
    return xs, ys


def _at_risk_times(curves: list[KaplanMeierCurve]) -> list[float]:
    return sorted({point.time for curve in curves for point in curve.points})


def compute_survival_graph(
    analysis: SurvivalResult, params: SurvivalGraphParams
) -> SurvivalGraphResult:
    """Build step curves, optional bands, censor ticks, and an at-risk table."""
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

    if params.show_confidence_bands:
        for index, curve in enumerate(analysis.curves):
            if not any(
                point.ci_lower is not None or point.ci_upper is not None for point in curve.points
            ):
                continue
            color = colors[index % len(colors)]
            fill_color = rgba(color, 0.15)
            upper_xs, upper_ys = _band_coordinates(curve.points, upper=True)
            lower_xs, lower_ys = _band_coordinates(curve.points, upper=False)
            figure.add_trace(
                go.Scatter(
                    x=upper_xs,
                    y=upper_ys,
                    mode="lines",
                    name=f"{escape_text(curve.group)} upper",
                    showlegend=False,
                    hoverinfo="skip",
                    line={"color": color, "width": 0},
                )
            )
            figure.add_trace(
                go.Scatter(
                    x=lower_xs,
                    y=lower_ys,
                    mode="lines",
                    name=f"{escape_text(curve.group)} lower",
                    showlegend=False,
                    hoverinfo="skip",
                    line={"color": color, "width": 0},
                    fill="tonexty",
                    fillcolor=fill_color,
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

    if params.show_at_risk_table and analysis.curves:
        times = _at_risk_times(analysis.curves)
        header = ["Time"] + [escape_text(curve.group) for curve in analysis.curves]
        values: list[list[Any]] = [[time for time in times]]
        for curve in analysis.curves:
            by_time = {point.time: point for point in curve.points}
            last = curve.subjects
            column: list[int] = []
            for time in times:
                point = by_time.get(time)
                if point is not None:
                    last = point.n_at_risk
                    column.append(last)
                    last = point.n_at_risk - point.events - point.censored
                else:
                    column.append(last)
            values.append(column)
        figure.add_trace(
            go.Table(
                name="At risk",
                header={"values": header},
                cells={"values": values},
                domain={"x": [0.0, 1.0], "y": [0.0, 0.18]},
            )
        )

    layout = continuous_layout(style, showlegend=bool(analysis.curves))
    layout["xaxis"]["rangemode"] = "tozero"
    layout["yaxis"]["range"] = [0.0, 1.02]
    if params.show_at_risk_table and analysis.curves:
        layout["yaxis"]["domain"] = [0.22, 1.0]
    payload = serialize_figure(figure, layout)
    return SurvivalGraphResult(
        table_id=analysis.table_id,
        table_name=analysis.table_name,
        kind=analysis.kind,
        params=params,
        figure=payload,
        groups=[curve.group for curve in analysis.curves],
        notes=notes,
    )
