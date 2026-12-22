"""Pure graph computation for Grouped tables."""

from __future__ import annotations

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
from app.stats.descriptive import (
    ColumnStats,
    DescriptiveInput,
    DescriptiveParams,
    compute_descriptive,
)
from app.stats.grouping import parse_pooled_group, resolve_grouped_columns

__all__ = ["compute_grouped_graph"]


def _stats_for_values(values: list[float], title: str, confidence_level: float) -> ColumnStats:
    result = compute_descriptive(
        DescriptiveInput(
            table_id=0,
            table_name="Grouped graph",
            kind="column",
            column_titles=[title],
            rows=[[str(value)] for value in values],
        ),
        DescriptiveParams(
            confidence_level=confidence_level,
            frequency_bins=1,
            alpha=0.05,
        ),
    )
    return result.columns[0]


def compute_grouped_graph(
    data: GroupedGraphInput, params: GroupedGraphParams
) -> GroupedGraphResult:
    """Pool replicate columns by group header and build a grouped bar figure."""
    if data.kind != "grouped":
        raise GraphInputError("Grouped graphs are supported for Grouped tables.")
    if not data.columns:
        raise GraphInputError("The table has no columns.")
    if any(column.role != "value" for column in data.columns):
        raise GraphInputError("Grouped tables only allow value columns.")

    scenes: list[GroupedGroupScene] = []
    for group_index, group in enumerate(resolve_grouped_columns(data.columns)):
        parsed = parse_pooled_group(data.rows, group.column_indices)
        scenes.append(
            GroupedGroupScene(
                group_index=group_index,
                title=group.title,
                column_indices=list(group.column_indices),
                values=parsed.values,
                missing=parsed.missing,
                non_numeric=parsed.non_numeric,
                stats=_stats_for_values(parsed.values, group.title, params.confidence_level),
            )
        )

    bracket_notes: list[str] = []
    effect_sizes: list[EffectSizeInterval] = []
    rank_intervals: list[RankDifferenceInterval] = []
    interval_graph = params.graph_type in {"effect-size", "rank-interval"}
    if params.bracket_source is not None:
        resolved_brackets = resolve_posthoc_brackets(
            params.bracket_source,
            table_id=data.table_id,
            table_name=data.table_name,
            kind=data.kind,
            columns=[column.model_dump() for column in data.columns],
            rows=data.rows,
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
