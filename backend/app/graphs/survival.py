"""Plotly figure builder for Kaplan-Meier survival curves with censor marks."""

from __future__ import annotations

import textwrap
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
from app.stats.survival import _format_p_value, _format_statistic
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


_LINE_HEIGHT_FACTOR = 1.45
_ANNOTATION_MAX_CHARS = 60


def _wrap_lines(text: str, max_chars: int) -> list[str]:
    if len(text) <= max_chars:
        return [text]
    lines = textwrap.wrap(
        text,
        width=max_chars,
        break_long_words=True,
        break_on_hyphens=False,
    )
    return lines or [text]


def _scaled_max_chars(font_size: float, reference_chars: int) -> int:
    return max(1, round(reference_chars * 14.0 / font_size))


def _escaped_lines(lines: list[str]) -> str:
    return "<br>".join(escape_text(line) for line in lines)


def _annotation_payload(text: str, style: Any) -> tuple[dict[str, Any], int]:

    lines = _wrap_lines(text, _scaled_max_chars(style.font_size, _ANNOTATION_MAX_CHARS))
    payload = {
        "text": _escaped_lines(lines),
        "xref": "paper",
        "yref": "paper",
        "x": 0.0,
        "y": 1.02,
        "xanchor": "left",
        "yanchor": "bottom",
        "showarrow": False,
        "font": {"size": style.font_size},
    }
    return payload, len(lines)


def _stack_annotations(
    annotations: list[dict[str, Any]], line_counts: list[int], font_size: float
) -> None:
    if len(annotations) < 2:
        return
    line_height = round(font_size * _LINE_HEIGHT_FACTOR)
    lines_below = 0
    for annotation, line_count in reversed(list(zip(annotations, line_counts, strict=True))):
        if lines_below:
            annotation["yshift"] = lines_below * line_height
        lines_below += line_count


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

    annotations: list[dict[str, Any]] = []
    annotation_line_counts: list[int] = []
    if analysis.curves and (params.show_median_annotations or params.show_log_rank_annotation):
        if params.show_median_annotations:
            parts: list[str] = []
            for curve in analysis.curves:
                if curve.median_survival is None:
                    parts.append(f"{escape_text(curve.group)} = not reached")
                else:
                    parts.append(
                        f"{escape_text(curve.group)} = {_format_statistic(curve.median_survival)}"
                    )
            text = "Median survival: " + ", ".join(parts)
            annotation, line_count = _annotation_payload(text, style)
            annotations.append(annotation)
            annotation_line_counts.append(line_count)
        if params.show_log_rank_annotation:
            log_rank = analysis.log_rank
            if (
                log_rank.available
                and log_rank.statistic is not None
                and log_rank.df is not None
                and log_rank.p_value is not None
            ):
                text = (
                    f"Log-rank: \u03c7\u00b2 = "
                    f"{_format_statistic(log_rank.statistic)}, "
                    f"df = {log_rank.df}, "
                    f"p = {_format_p_value(log_rank.p_value)}"
                )
            else:
                text = "Log-rank test: not available"
            annotation, line_count = _annotation_payload(text, style)
            annotations.append(annotation)
            annotation_line_counts.append(line_count)
        _stack_annotations(annotations, annotation_line_counts, style.font_size)

    layout = continuous_layout(style, showlegend=bool(analysis.curves))
    layout["xaxis"]["rangemode"] = "tozero"
    layout["yaxis"]["range"] = [0.0, 1.02]
    if params.show_at_risk_table and analysis.curves:
        layout["yaxis"]["domain"] = [0.22, 1.0]
    if annotations:
        layout["annotations"] = annotations
        total_lines = sum(annotation_line_counts)
        layout["margin"]["t"] = max(
            layout["margin"]["t"],
            round(style.font_size * _LINE_HEIGHT_FACTOR * total_lines + 18),
        )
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
