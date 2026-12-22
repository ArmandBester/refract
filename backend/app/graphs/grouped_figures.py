"""Plotly figure builder for Grouped table bar graphs."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import plotly.graph_objects as go

from app.graphs.brackets import EffectSizeInterval, RankDifferenceInterval
from app.graphs.common import (
    bar_error,
    category_layout,
    escape_text,
    format_number,
    serialize_figure,
)
from app.graphs.effect_size_figures import build_effect_size_figure
from app.graphs.models import (
    FigurePayload,
    GraphGroupResult,
    GroupedGraphParams,
    SignificanceBracket,
)
from app.graphs.rank_interval_figures import build_rank_interval_figure
from app.graphs.scene import GroupedGroupScene
from app.graphs.significance import render_significance_brackets

__all__ = ["BuiltGroupedFigure", "build_grouped_figure"]


@dataclass(frozen=True)
class BuiltGroupedFigure:
    figure: FigurePayload
    groups: list[GraphGroupResult]
    notes: list[str]


def _group_notes(scene: GroupedGroupScene) -> list[str]:
    if scene.non_numeric:
        return [f"{scene.non_numeric} non-numeric or non-finite cell(s) were ignored."]
    return []


def _group_result(
    scene: GroupedGroupScene,
    *,
    available: bool,
    note: str | None = None,
    notes: list[str],
) -> GraphGroupResult:
    return GraphGroupResult(
        group_index=scene.group_index,
        title=scene.title,
        column_indices=list(scene.column_indices),
        n=len(scene.values),
        missing=scene.missing,
        non_numeric=scene.non_numeric,
        available=available,
        note=note,
        notes=notes,
    )


def build_grouped_figure(
    scenes: list[GroupedGroupScene],
    params: GroupedGraphParams,
    brackets: list[SignificanceBracket],
    effect_sizes: list[EffectSizeInterval],
    rank_intervals: list[RankDifferenceInterval],
) -> BuiltGroupedFigure:
    """Build a grouped bar figure from pooled replicate group scenes."""
    style = params.style
    if params.graph_type in {"effect-size", "rank-interval"}:
        if params.graph_type == "effect-size":
            payload, notes = build_effect_size_figure(
                effect_sizes,
                style,
                significance_brackets=params.significance_brackets,
                bracket_source=params.bracket_source,
            )
        else:
            payload, notes = build_rank_interval_figure(
                rank_intervals,
                style,
                significance_brackets=params.significance_brackets,
                bracket_source=params.bracket_source,
            )
        return BuiltGroupedFigure(
            figure=payload,
            groups=[
                _group_result(
                    scene,
                    available=bool(scene.values),
                    note=None if scene.values else "No numeric values",
                    notes=_group_notes(scene),
                )
                for scene in scenes
            ],
            notes=notes,
        )
    titles = [scene.title for scene in scenes]
    figure = go.Figure()
    results: list[GraphGroupResult] = []

    for position, scene in enumerate(scenes):
        notes = _group_notes(scene)
        values = scene.values
        if not values:
            results.append(
                _group_result(
                    scene,
                    available=False,
                    note="No numeric values",
                    notes=notes,
                )
            )
            continue
        bar_value = scene.stats.mean if params.bar_statistic == "mean" else scene.stats.median
        if bar_value is None or not math.isfinite(bar_value):
            results.append(
                _group_result(
                    scene,
                    available=False,
                    note="Bar summary could not be computed for these data",
                    notes=notes,
                )
            )
            continue

        error: float | None = None
        if params.error_bar != "none":
            error, error_notes = bar_error(scene.stats, params.error_bar, subject="group")
            notes.extend(error_notes)

        trace_args: dict[str, Any] = {
            "x": [float(position)],
            "y": [bar_value],
            "name": scene.title,
            "marker": {"color": style.color},
            "width": 0.6,
        }
        if error is not None:
            trace_args["error_y"] = {
                "type": "data",
                "array": [error],
                "visible": True,
                "color": style.color,
            }
        if params.show_labels:
            label = f"{params.bar_statistic} = {format_number(bar_value)}, n = {len(values)}"
            trace_args["text"] = [label]
            trace_args["textposition"] = "outside"
            trace_args["cliponaxis"] = False
            trace_args["hovertemplate"] = (
                f"{escape_text(scene.title)}<br>{escape_text(label)}<extra></extra>"
            )
        else:
            trace_args["hovertemplate"] = (
                f"{escape_text(scene.title)}<br>Value: %{{y}}<extra></extra>"
            )
        figure.add_trace(go.Bar(**trace_args))
        results.append(_group_result(scene, available=True, notes=notes))

    payload = serialize_figure(figure, category_layout(style, titles))
    bracket_notes: list[str] = []
    if brackets:
        tops: list[float | None] = []
        bottoms: list[float | None] = []
        for scene in scenes:
            if not scene.values:
                tops.append(None)
                bottoms.append(None)
                continue
            bottoms.append(min(scene.values))
            top = max(scene.values)
            bar_value = scene.stats.mean if params.bar_statistic == "mean" else scene.stats.median
            if bar_value is not None and math.isfinite(bar_value):
                error = 0.0
                if params.error_bar != "none":
                    error_value, _ = bar_error(scene.stats, params.error_bar, subject="group")
                    if error_value is not None and math.isfinite(error_value):
                        error = error_value
                top = max(top, bar_value + error)
            tops.append(top)
        render = render_significance_brackets(
            brackets,
            titles,
            tops,
            style,
            mins=bottoms,
            include_zero=True,
            graph_label="graph",
        )
        bracket_notes = render.notes
        if render.shapes or render.annotations:
            layout = dict(payload.layout)
            shapes = list(layout.get("shapes") or [])
            shapes.extend(render.shapes)
            if shapes:
                layout["shapes"] = shapes
            annotations = list(layout.get("annotations") or [])
            annotations.extend(render.annotations)
            if annotations:
                layout["annotations"] = annotations
            if render.y_range is not None:
                yaxis = dict(layout.get("yaxis") or {})
                yaxis["range"] = list(render.y_range)
                layout["yaxis"] = yaxis
            payload = FigurePayload(data=payload.data, layout=layout)
    source_notes = (
        []
        if any(group.available for group in results)
        else ["No groups could be plotted for this graph."]
    )
    return BuiltGroupedFigure(figure=payload, groups=results, notes=[*source_notes, *bracket_notes])
