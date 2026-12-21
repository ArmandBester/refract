from __future__ import annotations

from app.graphs.column import compute_column_graph
from app.graphs.models import (
    ColumnGraphInput,
    ColumnGraphParams,
    ColumnGraphResult,
)
from app.models import DataTable
from app.stats.column_data import column_title


def _column_titles(table: DataTable) -> list[str]:
    return [column_title(column, index) for index, column in enumerate(table.columns)]


def table_to_column_graph_input(table: DataTable) -> ColumnGraphInput:
    return ColumnGraphInput(
        table_id=table.id,
        table_name=table.name,
        kind=table.kind,
        column_titles=_column_titles(table),
        rows=table.rows,
    )


def column_graph_table(table: DataTable, params: ColumnGraphParams) -> ColumnGraphResult:
    """Build a column graph figure from a table snapshot."""
    return compute_column_graph(table_to_column_graph_input(table), params)


__all__ = [
    "column_graph_table",
    "table_to_column_graph_input",
]
