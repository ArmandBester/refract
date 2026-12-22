"""Significance bracket validation and Plotly layout helpers."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from app.graphs.common import escape_text, line_shape
from app.graphs.models import GraphInputError, GraphStyle, SignificanceBracket

__all__ = ["BracketRender", "render_significance_brackets", "validate_bracket_targets"]


@dataclass(frozen=True)
class BracketRender:
    shapes: list[dict[str, Any]]
    annotations: list[dict[str, Any]]
    y_range: tuple[float, float] | None
    notes: list[str]


def validate_bracket_targets(
    brackets: list[SignificanceBracket],
    category_count: int,
    *,
    graph_label: str,
) -> None:
    """Validate category indices and duplicate pairs, and report input errors."""
    seen: set[tuple[int, int]] = set()
    for bracket in brackets:
        for index in (bracket.group_a_index, bracket.group_b_index):
            if index >= category_count:
                raise GraphInputError(
                    f"Significance bracket {bracket.group_a_index}-{bracket.group_b_index} "
                    f"refers to a category that does not exist in this {graph_label}."
                )
        pair = (
            min(bracket.group_a_index, bracket.group_b_index),
            max(bracket.group_a_index, bracket.group_b_index),
        )
        if pair in seen:
            raise GraphInputError(
                "Only one significance bracket is allowed for each pair of categories."
            )
        seen.add(pair)


def render_significance_brackets(
    brackets: list[SignificanceBracket],
    titles: list[str],
    tops: list[float | None],
    style: GraphStyle,
    *,
    mins: list[float | None] | None = None,
    include_zero: bool = False,
    graph_label: str,
) -> BracketRender:
    """Draw non-overlapping brackets above available categories."""
    validate_bracket_targets(brackets, len(titles), graph_label=graph_label)
    if not brackets:
        return BracketRender(shapes=[], annotations=[], y_range=None, notes=[])

    available_tops = [
        top for top in tops if top is not None and math.isfinite(top)
    ]
    if not available_tops:
        return BracketRender(
            shapes=[],
            annotations=[],
            y_range=None,
            notes=["Significance brackets were skipped because no categories are plotted."],
        )

    available_mins = [
        bottom for bottom in (mins or []) if bottom is not None and math.isfinite(bottom)
    ]
    data_min = min(available_mins) if available_mins else min(available_tops)
    data_max = max(available_tops)
    if include_zero:
        data_min = min(data_min, 0.0)
        data_max = max(data_max, 0.0)
    span = max(data_max - data_min, abs(data_max), 1.0)
    step = 0.12 * span
    leg = 0.04 * span
    lowest = data_max + 0.10 * span

    drawable: list[tuple[str, float, float]] = []
    notes: list[str] = []
    for bracket in brackets:
        a_index = bracket.group_a_index
        b_index = bracket.group_b_index
        top_a = tops[a_index]
        top_b = tops[b_index]
        if top_a is None or top_b is None or not (math.isfinite(top_a) and math.isfinite(top_b)):
            notes.append(
                "Significance bracket was skipped because one of its categories is not plotted: "
                f"{titles[a_index]} and {titles[b_index]}."
            )
            continue
        x0, x1 = sorted((float(a_index), float(b_index)))
        drawable.append((bracket.label, x0, x1))

    if not drawable:
        return BracketRender(shapes=[], annotations=[], y_range=None, notes=notes)

    drawable.sort(key=lambda item: (item[1], item[2]))
    level_ends: list[float] = []
    placements: list[tuple[float, float, str, int]] = []
    for label, x0, x1 in drawable:
        for level, last_end in enumerate(level_ends):
            if x0 > last_end:
                level_ends[level] = x1
                placements.append((x0, x1, label, level))
                break
        else:
            level_ends.append(x1)
            placements.append((x0, x1, label, len(level_ends) - 1))

    shapes: list[dict[str, Any]] = []
    annotations: list[dict[str, Any]] = []
    for x0, x1, label, level in placements:
        y = lowest + level * step
        shapes.append(line_shape(x0, x1, y, y, style.color))
        shapes.append(line_shape(x0, x0, y - leg, y, style.color))
        shapes.append(line_shape(x1, x1, y - leg, y, style.color))
        annotations.append(
            {
                "x": (x0 + x1) / 2.0,
                "y": y,
                "xref": "x",
                "yref": "y",
                "text": escape_text(label),
                "showarrow": False,
                "yshift": 4,
                "font": {"color": style.color, "size": style.font_size},
                "xanchor": "center",
                "yanchor": "bottom",
            }
        )

    top_level = max(level for _, _, _, level in placements)
    y_upper = lowest + top_level * step + 0.10 * span
    y_lower = data_min - 0.08 * span
    return BracketRender(
        shapes=shapes,
        annotations=annotations,
        y_range=(y_lower, y_upper),
        notes=notes,
    )
