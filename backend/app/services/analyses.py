from __future__ import annotations

from app.models import DataTable
from app.stats.descriptive import (
    ColumnStats,
    DescriptiveInput,
    DescriptiveParams,
    DescriptiveResult,
    compute_descriptive,
)


def _column_title(column: dict[str, object], index: int) -> str:
    title = column.get("title")
    return title if isinstance(title, str) else f"Column {index + 1}"


def table_to_descriptive_input(table: DataTable) -> DescriptiveInput:
    column_titles = [_column_title(column, index) for index, column in enumerate(table.columns)]
    return DescriptiveInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        column_titles=column_titles,
        rows=table.rows,
    )


def describe_table(table: DataTable, params: DescriptiveParams) -> DescriptiveResult:
    """Run the pure descriptive statistics analysis on a table snapshot."""
    return compute_descriptive(table_to_descriptive_input(table), params)


__all__ = ["ColumnStats", "describe_table", "table_to_descriptive_input"]
