"""Pure graph computation for Column tables."""

from __future__ import annotations

from typing import Any

from app.graphs.brackets import (
    EffectSizeInterval,
    RankDifferenceInterval,
    resolve_posthoc_brackets,
)
from app.graphs.column_figures import build_column_figure
from app.graphs.models import (
    ColumnGraphInput,
    ColumnGraphParams,
    ColumnGraphResult,
    GraphInputError,
)
from app.graphs.scene import ColumnScene
from app.stats.column_data import ParsedColumn, parse_numeric_column
from app.stats.descriptive_models import DescriptiveResult

__all__ = ["compute_column_graph", "validate_column_graph_input"]


def validate_column_graph_input(data: ColumnGraphInput) -> None:
    if data.kind != "column":
        raise GraphInputError("Column graphs are supported for Column tables.")
    if not data.column_titles:
        raise GraphInputError("The table has no columns.")


def compute_column_graph(
    data: ColumnGraphInput,
    params: ColumnGraphParams,
    *,
    descriptive: DescriptiveResult,
    posthoc: Any = None,
) -> ColumnGraphResult:
    """Build a Plotly figure and column availability notes from precomputed analyses."""
    validate_column_graph_input(data)

    if getattr(data, "entry_mode", "raw") == "summary":
        parsed_values = []
        for index, _title in enumerate(data.column_titles):
            stat = descriptive.columns[index]
            value = stat.mean if stat.mean is not None else None
            parsed_values.append(
                ParsedColumn(
                    values=[value] if value is not None else [],
                    row_indices=[0] if value is not None else [],
                )
            )
    else:
        parsed_values = [
            parse_numeric_column(data.rows, index)
            for index in range(len(data.column_titles))
        ]
    scenes = [
        ColumnScene(
            column_index=index,
            title=title,
            parsed=parsed_values[index],
            stats=descriptive.columns[index],
        )
        for index, title in enumerate(data.column_titles)
    ]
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
    built = build_column_figure(scenes, params, brackets, effect_sizes, rank_intervals)
    return ColumnGraphResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        figure=built.figure,
        columns=built.columns,
        brackets=brackets,
        notes=[*built.notes, *bracket_notes],
    )
