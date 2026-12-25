"""Pure graph computation for Grouped tables."""

from __future__ import annotations

from typing import Any

from app.graphs.brackets import (
    EffectSizeInterval,
    RankDifferenceInterval,
    resolve_posthoc_brackets,
)
from app.graphs.grouped_figures import build_grouped_figure
from app.graphs.models import (
    GraphInputError,
    GroupedGraphInput,
    GroupedGraphParams,
    GroupedGraphResult,
)
from app.graphs.scene import GroupedGroupScene
from app.stats.descriptive import ColumnStats
from app.stats.grouping import parse_pooled_group, resolve_grouped_columns

__all__ = ["compute_grouped_graph", "validate_grouped_graph_input"]


def validate_grouped_graph_input(data: GroupedGraphInput) -> None:
    if data.kind != "grouped":
        raise GraphInputError("Grouped graphs are supported for Grouped tables.")
    if not data.columns:
        raise GraphInputError("The table has no columns.")
    if any(column.role != "value" for column in data.columns):
        raise GraphInputError("Grouped tables only allow value columns.")


def compute_grouped_graph(
    data: GroupedGraphInput,
    params: GroupedGraphParams,
    *,
    group_stats: list[ColumnStats],
    posthoc: Any = None,
) -> GroupedGraphResult:
    """Pool replicate columns by group header and build a grouped bar figure."""
    validate_grouped_graph_input(data)
    groups = resolve_grouped_columns(data.columns)
    if len(group_stats) != len(groups):
        raise GraphInputError("Grouped graphs require one descriptive result per group.")

    scenes: list[GroupedGroupScene] = []
    for group_index, group in enumerate(groups):
        parsed = parse_pooled_group(data.rows, group.column_indices)
        scenes.append(
            GroupedGroupScene(
                group_index=group_index,
                title=group.title,
                column_indices=list(group.column_indices),
                values=parsed.values,
                missing=parsed.missing,
                non_numeric=parsed.non_numeric,
                stats=group_stats[group_index],
            )
        )

    bracket_notes: list[str] = []
    effect_sizes: list[EffectSizeInterval] = []
    rank_intervals: list[RankDifferenceInterval] = []
    interval_graph = params.graph_type in {"effect-size", "rank-interval"}
    if params.bracket_source is not None:
        if posthoc is None:
            raise GraphInputError("Bracket source requires a precomputed post-hoc result.")
        resolved_brackets = resolve_posthoc_brackets(
            params.bracket_source,
            posthoc,
            include_effect_sizes=params.graph_type == "effect-size",
            include_rank_intervals=params.graph_type == "rank-interval",
        )
        brackets = [] if interval_graph else resolved_brackets.brackets
        effect_sizes = resolved_brackets.effect_sizes
        rank_intervals = resolved_brackets.rank_intervals
        bracket_notes = resolved_brackets.notes
    else:
        brackets = params.significance_brackets
    built = build_grouped_figure(scenes, params, brackets, effect_sizes, rank_intervals)
    return GroupedGraphResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        figure=built.figure,
        groups=built.groups,
        brackets=brackets,
        notes=[*built.notes, *bracket_notes],
    )
