"""Plotly figure builder for post-hoc Hedges' g effect-size interval plots."""

from __future__ import annotations

from typing import Any

import plotly.graph_objects as go

from app.graphs.bracket_models import PosthocBracketSource
from app.graphs.brackets import EffectSizeInterval
from app.graphs.common import escape_text, line_shape, serialize_figure, style_layout
from app.graphs.models import FigurePayload, GraphInputError, GraphStyle, SignificanceBracket

__all__ = ["build_effect_size_figure"]


def build_effect_size_figure(
    intervals: list[EffectSizeInterval],
    style: GraphStyle,
    *,
    significance_brackets: list[SignificanceBracket],
    bracket_source: PosthocBracketSource | None,
) -> tuple[FigurePayload, list[str]]:
    """Build a horizontal Hedges' g interval plot with a zero reference line."""
    if significance_brackets:
        raise GraphInputError(
            "Manual significance brackets are not supported for effect-size graphs."
        )
    if bracket_source is None:
        raise GraphInputError(
            "Effect-size graphs require bracket_source with a mean-comparison post-hoc method."
        )
    if bracket_source.analysis in {"dunn-posthoc", "nemenyi"}:
        raise GraphInputError("Effect-size graphs require a mean-comparison post-hoc method.")
    figure = go.Figure()
    notes: list[str] = []
    if not intervals:
        notes.append("No effect sizes could be computed for these data.")
        payload = serialize_figure(figure, style_layout(style))
        return payload, notes

    positions = [float(index) for index in range(len(intervals))]
    labels = [f"{interval.group_a_title} vs {interval.group_b_title}" for interval in intervals]
    effects = [interval.effect_size for interval in intervals]
    upper_errors = [interval.ci_upper - interval.effect_size for interval in intervals]
    lower_errors = [interval.effect_size - interval.ci_lower for interval in intervals]
    confidence_percent = f"{float(bracket_source.params.confidence_level) * 100:g}%"
    figure.add_trace(
        go.Scatter(
            x=effects,
            y=positions,
            mode="markers",
            marker={"color": style.color, "size": style.point_size},
            error_x={
                "type": "data",
                "symmetric": False,
                "array": upper_errors,
                "arrayminus": lower_errors,
                "color": style.color,
                "thickness": 1.5,
                "width": 4,
            },
            customdata=[
                [
                    escape_text(label),
                    interval.ci_lower,
                    interval.ci_upper,
                    confidence_percent,
                ]
                for label, interval in zip(labels, intervals, strict=True)
            ],
            hovertemplate=(
                "%{customdata[0]}<br>Hedges' g: %{x:.4g}"
                "<br>%{customdata[3]} CI: [%{customdata[1]:.4g}, %{customdata[2]:.4g}]"
                "<extra></extra>"
            ),
        )
    )
    shapes: list[dict[str, Any]] = [
        line_shape(0.0, 0.0, -0.5, len(intervals) - 0.5, style.color, width=1.0)
    ]
    layout = style_layout(style, shapes=shapes)
    layout["xaxis"] = {
        "automargin": True,
        "title": {"text": "Hedges' g"},
        "zeroline": False,
    }
    layout["yaxis"] = {
        "automargin": True,
        "title": {"text": "Comparison"},
        "tickmode": "array",
        "tickvals": positions,
        "ticktext": [escape_text(label) for label in labels],
        "range": [-0.6, max(0.6, len(intervals) - 0.4)],
    }
    return serialize_figure(figure, layout), notes
