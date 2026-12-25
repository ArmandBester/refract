from __future__ import annotations

from typing import Any

from app.graphs.column import compute_column_graph
from app.graphs.grouped import compute_grouped_graph
from app.graphs.models import (
    ColumnGraphInput,
    ColumnGraphParams,
    ColumnGraphResult,
    GroupedGraphInput,
    GroupedGraphParams,
    GroupedGraphResult,
)
from app.models import DataTable
from app.services.analysis_registry import ANALYSIS_SPECS
from app.stats.descriptive import (
    ColumnStats,
    DescriptiveInput,
    DescriptiveParams,
    DescriptiveResult,
    compute_descriptive,
)
from app.stats.grouping import parse_pooled_group, resolve_grouped_columns


def sample_descriptive() -> DescriptiveResult:
    return compute_descriptive(
        DescriptiveInput(
            table_id=0,
            table_name="Sample",
            kind="column",
            column_titles=["A"],
            rows=[["1"]],
        ),
        DescriptiveParams(),
    )


def _column_table(data: ColumnGraphInput) -> DataTable:
    return DataTable(
        id=data.table_id,
        name=data.table_name,
        kind=data.kind,
        columns=[{"title": title, "role": "value", "group": None} for title in data.column_titles],
        rows=data.rows,
    )


def _grouped_table(data: GroupedGraphInput) -> DataTable:
    return DataTable(
        id=data.table_id,
        name=data.table_name,
        kind=data.kind,
        columns=[
            {"title": column.title, "role": column.role, "group": column.group}
            for column in data.columns
        ],
        rows=data.rows,
    )


def _posthoc_result(table: DataTable, params: ColumnGraphParams | GroupedGraphParams) -> Any:
    source = params.bracket_source
    if source is None:
        return None
    return ANALYSIS_SPECS[source.analysis].run(table, source.params)


def column_descriptive(data: ColumnGraphInput, params: ColumnGraphParams) -> DescriptiveResult:
    return compute_descriptive(
        DescriptiveInput(
            table_id=data.table_id,
            table_name=data.table_name,
            kind=data.kind,
            column_titles=data.column_titles,
            rows=data.rows,
        ),
        DescriptiveParams(
            confidence_level=params.confidence_level,
            frequency_bins=params.frequency_bins,
            alpha=0.05,
        ),
    )


def column_analyses(
    data: ColumnGraphInput, params: ColumnGraphParams
) -> tuple[DescriptiveResult, Any]:
    return column_descriptive(data, params), _posthoc_result(_column_table(data), params)


def grouped_stats(data: GroupedGraphInput, params: GroupedGraphParams) -> list[ColumnStats]:
    stats: list[ColumnStats] = []
    for group in resolve_grouped_columns(data.columns):
        parsed = parse_pooled_group(data.rows, group.column_indices)
        result = compute_descriptive(
            DescriptiveInput(
                table_id=0,
                table_name="Grouped graph",
                kind="column",
                column_titles=[group.title],
                rows=[[str(value)] for value in parsed.values],
            ),
            DescriptiveParams(
                confidence_level=params.confidence_level,
                frequency_bins=1,
                alpha=0.05,
            ),
        )
        stats.append(result.columns[0])
    return stats


def grouped_analyses(
    data: GroupedGraphInput, params: GroupedGraphParams
) -> tuple[list[ColumnStats], Any]:
    return grouped_stats(data, params), _posthoc_result(_grouped_table(data), params)


def build_column_graph(data: ColumnGraphInput, params: ColumnGraphParams) -> ColumnGraphResult:
    descriptive, posthoc = column_analyses(data, params)
    return compute_column_graph(data, params, descriptive=descriptive, posthoc=posthoc)


def build_grouped_graph(data: GroupedGraphInput, params: GroupedGraphParams) -> GroupedGraphResult:
    stats, posthoc = grouped_analyses(data, params)
    return compute_grouped_graph(data, params, group_stats=stats, posthoc=posthoc)
