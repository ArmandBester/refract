"""Pure graph computation for Grouped tables."""

from __future__ import annotations

from app.graphs.grouped_figures import build_grouped_figure
from app.graphs.models import (
    GraphInputError,
    GroupedGraphInput,
    GroupedGraphParams,
    GroupedGraphResult,
)
from app.graphs.scene import GroupedGroupScene
from app.stats.column_data import parse_numeric_column
from app.stats.descriptive import (
    ColumnStats,
    DescriptiveInput,
    DescriptiveParams,
    compute_descriptive,
)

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

    order: list[tuple[str, int | str]] = []
    titles_by_key: dict[tuple[str, int | str], str] = {}
    indices_by_key: dict[tuple[str, int | str], list[int]] = {}
    for index, column in enumerate(data.columns):
        label = column.group.strip() if column.group else ""
        if label:
            key: tuple[str, int | str] = ("group", label)
            title = label
        else:
            key = ("column", index)
            title = column.title if column.title.strip() else f"Column {index + 1}"
        if key not in titles_by_key:
            order.append(key)
            titles_by_key[key] = title
            indices_by_key[key] = []
        indices_by_key[key].append(index)

    scenes: list[GroupedGroupScene] = []
    for group_index, key in enumerate(order):
        title = titles_by_key[key]
        column_indices = indices_by_key[key]
        values: list[float] = []
        missing = 0
        non_numeric = 0
        for column_index in column_indices:
            parsed = parse_numeric_column(data.rows, column_index)
            values.extend(parsed.values)
            missing += parsed.missing
            non_numeric += parsed.non_numeric
        scenes.append(
            GroupedGroupScene(
                group_index=group_index,
                title=title,
                column_indices=column_indices,
                values=values,
                missing=missing,
                non_numeric=non_numeric,
                stats=_stats_for_values(values, title, params.confidence_level),
            )
        )

    built = build_grouped_figure(scenes, params)
    return GroupedGraphResult(
        table_id=data.table_id,
        table_name=data.table_name,
        kind=data.kind,
        params=params,
        figure=built.figure,
        groups=built.groups,
        notes=built.notes,
    )
