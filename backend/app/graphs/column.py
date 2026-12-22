"""Pure graph computation for Column tables."""

from __future__ import annotations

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
from app.stats.column_data import parse_numeric_column
from app.stats.descriptive import (
    DescriptiveInput,
    DescriptiveParams,
    compute_descriptive,
)
from app.stats.descriptive_models import DescriptiveInputError

__all__ = ["compute_column_graph"]


def compute_column_graph(data: ColumnGraphInput, params: ColumnGraphParams) -> ColumnGraphResult:
    """Build a Plotly figure and column availability notes from a table snapshot."""
    if data.kind != "column":
        raise GraphInputError("Column graphs are supported for Column tables.")
    if not data.column_titles:
        raise GraphInputError("The table has no columns.")

    descriptive_params = DescriptiveParams(
        confidence_level=params.confidence_level,
        frequency_bins=params.frequency_bins,
        alpha=0.05,
    )
    try:
        descriptive = compute_descriptive(
            DescriptiveInput(
                table_id=data.table_id,
                table_name=data.table_name,
                kind=data.kind,
                column_titles=data.column_titles,
                rows=data.rows,
            ),
            descriptive_params,
        )
    except DescriptiveInputError as exc:
        raise GraphInputError(str(exc)) from exc

    scenes = [
        ColumnScene(
            column_index=index,
            title=title,
            parsed=parse_numeric_column(data.rows, index),
            stats=descriptive.columns[index],
        )
        for index, title in enumerate(data.column_titles)
    ]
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
            columns=[
                {"title": title, "role": "value", "group": None} for title in data.column_titles
            ],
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
