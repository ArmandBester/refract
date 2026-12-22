"""Plotly volcano figure builder for multiple t-test results."""

from __future__ import annotations

import math
from typing import Any

import plotly.graph_objects as go

from app.graphs.common import continuous_layout, escape_text, serialize_figure
from app.graphs.models import (
    FigurePayload,
    VolcanoDirection,
    VolcanoGraphParams,
    VolcanoGraphResult,
    VolcanoPointResult,
)
from app.stats.multiple_t_models import MultipleTResult

__all__ = ["compute_volcano_graph"]

_FLOOR_NEG_LOG10_P = 300.0
_REFERENCE_COLOR = "#6b7280"
_TRACE_META = {
    "up": ("Up (significant)", "up"),
    "down": ("Down (significant)", "down"),
    "none": ("Not significant", "none"),
}


def _neg_log10_p(p_value: float) -> tuple[float, bool]:
    if p_value <= 0.0:
        return _FLOOR_NEG_LOG10_P, True
    value = -math.log10(p_value)
    if not math.isfinite(value):
        return _FLOOR_NEG_LOG10_P, True
    return value, False


def _build_points(
    analysis: MultipleTResult, params: VolcanoGraphParams
) -> tuple[list[VolcanoPointResult], list[str]]:
    points: list[VolcanoPointResult] = []
    notes: list[str] = []
    floored = False
    unavailable = 0
    for comparison in analysis.comparisons:
        effect = (
            comparison.estimate
            if params.effect_metric == "mean_difference"
            else comparison.effect_size
        )
        p_value = (
            comparison.p_value if params.p_value_type == "raw" else comparison.adjusted_p_value
        )
        point_note = comparison.note
        available = (
            comparison.available
            and effect is not None
            and math.isfinite(effect)
            and p_value is not None
            and math.isfinite(p_value)
        )
        if not available:
            unavailable += 1
            if point_note is None and comparison.available:
                point_note = "Selected effect size or p-value is not available."
            points.append(
                VolcanoPointResult(
                    comparison_index=comparison.comparison_index,
                    group_a_index=comparison.group_a_index,
                    group_b_index=comparison.group_b_index,
                    group_a_title=comparison.group_a_title,
                    group_b_title=comparison.group_b_title,
                    available=False,
                    note=point_note,
                )
            )
            continue
        assert effect is not None and p_value is not None
        neg_log10_p, was_floored = _neg_log10_p(p_value)
        if was_floored:
            floored = True
        significant = p_value <= params.alpha and effect != 0.0
        direction: VolcanoDirection
        if significant:
            direction = "up" if effect > 0.0 else "down"
        else:
            direction = "none"
        points.append(
            VolcanoPointResult(
                comparison_index=comparison.comparison_index,
                group_a_index=comparison.group_a_index,
                group_b_index=comparison.group_b_index,
                group_a_title=comparison.group_a_title,
                group_b_title=comparison.group_b_title,
                available=True,
                effect=float(effect),
                p_value=float(p_value),
                neg_log10_p=float(neg_log10_p),
                significant=significant,
                direction=direction,
                note=point_note,
            )
        )
    if floored:
        notes.append(
            "One or more p-values underflowed to zero; they are plotted at -log10(1e-300) = 300."
        )
    if unavailable:
        notes.append(f"{unavailable} comparison(s) were unavailable and are not plotted.")
    if not any(point.available for point in points):
        notes.append("No comparisons could be plotted for this volcano graph.")
    return points, notes


def _reference_shapes(params: VolcanoGraphParams) -> list[dict[str, Any]]:
    horizontal_y = -math.log10(params.alpha)
    shapes: list[dict[str, Any]] = [
        {
            "type": "line",
            "xref": "paper",
            "yref": "y",
            "x0": 0.0,
            "x1": 1.0,
            "y0": horizontal_y,
            "y1": horizontal_y,
            "line": {"color": _REFERENCE_COLOR, "width": 1.0, "dash": "dash"},
        }
    ]
    thresholds = (
        [0.0]
        if params.effect_threshold == 0.0
        else [
            -params.effect_threshold,
            params.effect_threshold,
        ]
    )
    for x_value in thresholds:
        shapes.append(
            {
                "type": "line",
                "xref": "x",
                "yref": "paper",
                "x0": x_value,
                "x1": x_value,
                "y0": 0.0,
                "y1": 1.0,
                "line": {"color": _REFERENCE_COLOR, "width": 1.0, "dash": "dash"},
            }
        )
    return shapes


def _build_figure(points: list[VolcanoPointResult], params: VolcanoGraphParams) -> FigurePayload:
    style = params.style
    figure = go.Figure()
    colors = {
        "up": style.color,
        "down": style.down_color,
        "none": style.non_significant_color,
    }
    for key in ("up", "down", "none"):
        bucket = [point for point in points if point.available and point.direction == key]
        if not bucket:
            continue
        x_values = [point.effect for point in bucket]
        y_values = [point.neg_log10_p for point in bucket]
        p_values = [point.p_value for point in bucket]
        labels = [
            escape_text(f"{point.group_a_title} vs {point.group_b_title}") for point in bucket
        ]
        name, _ = _TRACE_META[key]
        trace_args: dict[str, Any] = {
            "x": x_values,
            "y": y_values,
            "mode": "markers+text" if params.show_labels else "markers",
            "name": name,
            "marker": {
                "color": colors[key],
                "size": style.point_size,
                "symbol": style.point_shape,
            },
            "customdata": p_values,
            "hovertemplate": (
                "%{text}<br>Effect: %{x:.6g}<br>"
                f"p ({params.p_value_type}): %{{customdata:.6g}}<extra></extra>"
                if params.show_labels
                else (
                    f"{escape_text(name)}<br>Effect: %{{x:.6g}}<br>"
                    f"p ({params.p_value_type}): %{{customdata:.6g}}<extra></extra>"
                )
            ),
        }
        if params.show_labels:
            trace_args["text"] = labels
            trace_args["textposition"] = "top center"
        figure.add_trace(go.Scatter(**trace_args))
    layout = continuous_layout(
        style,
        showlegend=True,
        shapes=_reference_shapes(params),
    )
    return serialize_figure(figure, layout)


def compute_volcano_graph(
    analysis: MultipleTResult, params: VolcanoGraphParams
) -> VolcanoGraphResult:
    """Build a volcano plot from a validated multiple-t-test result."""
    points, notes = _build_points(analysis, params)
    if params.alpha != analysis.params.alpha:
        notes.append(
            "Volcano significance uses volcano alpha = "
            f"{params.alpha:g}; the multiple-t-test analysis used alpha = "
            f"{analysis.params.alpha:g}."
        )
    figure = _build_figure(points, params)
    return VolcanoGraphResult(
        table_id=analysis.table_id,
        table_name=analysis.table_name,
        kind=analysis.kind,
        params=params,
        groups=analysis.groups,
        figure=figure,
        points=points,
        notes=notes,
    )
